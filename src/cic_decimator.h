#pragma once
#include <stdint.h>
#include <string.h> // memset
#include "cic_config.h"

/* =========================
   Compile-time checks / definitions
   ========================= */

#if CIC_N < 1
#error "CIC_N must be at least 1"
#endif

#if CIC_R < 2
#error "CIC_R must be at least 2"
#endif

#if CIC_M < 1
#error "CIC_M must be at least 1"
#endif

#if (CIC_WORD_BITS % 8) != 0
#error "CIC_WORD_BITS must be a multiple of 8"
#endif

#define CIC_N_BYTES (CIC_WORD_BITS / 8)

/* =========================
   Types
   ========================= */

// Multi-precision word type
typedef uint8_t cic_word_t[CIC_N_BYTES];

// CIC decimator state
typedef struct {
   cic_word_t integrator[CIC_N];        // N integrator states @ Fs
   cic_word_t comb_delay[CIC_N][CIC_M]; // N delay lines @ Fs/R (length M each)
   cic_word_t y;                        // current output @ Fs/R
   uint8_t available;                   // new output ready flag
   uint16_t decim_ctr;                  // counts 0..CIC_R-1
} CICDecimator;

/* =========================
   Low-level multi-precision ops
   (byte-array, little-endian)
   ========================= */

// 8-bit add with carry flag
static inline uint8_t add8_carry(uint8_t a, uint8_t b, uint8_t* carry) {
   uint8_t s1 = (uint8_t)(a + b);
   uint8_t c1 = (s1 < a); // carry from a+b
   uint8_t s2 = (uint8_t)(s1 + *carry);
   uint8_t c2 = (s2 < s1); // carry from +carry
   *carry     = (uint8_t)(c1 | c2);
   return s2;
}

// 8-bit sub with borrow flag
static inline uint8_t sub8_borrow(uint8_t a, uint8_t b, uint8_t* borrow) {
   // compute b + borrow (mod 256) and detect if that addition overflowed
   uint8_t b1 = (uint8_t)(b + *borrow);
   uint8_t c  = (b1 < b); // carry from b+borrow (means it wrapped)

   // subtract; borrow occurs if a < b1
   uint8_t r  = (uint8_t)(a - b1);
   uint8_t b0 = (a < b1);

   // If b+borrow wrapped, then b1 is "smaller" but represents a value > 255,
   // which guarantees a borrow regardless of a. So borrow = b0 OR c.
   *borrow = (uint8_t)(b0 | c);
   return r;
}

// Multi-precision addition: dst += src
static inline void mp_add(cic_word_t dst, const cic_word_t src) {
   uint8_t carry = 0;
   for (uint8_t i = 0; i < CIC_N_BYTES; i++) {
      dst[i] = add8_carry(dst[i], src[i], &carry);
   }
}

// Multi-precision subtraction: dst -= src
static inline void mp_sub(cic_word_t dst, const cic_word_t src) {
   uint8_t borrow = 0;
   for (uint8_t i = 0; i < CIC_N_BYTES; i++) {
      dst[i] = sub8_borrow(dst[i], src[i], &borrow);
   }
}

// Multi-precision copy: dst = src
static inline void mp_copy(cic_word_t dst, const cic_word_t src) {
   for (uint8_t i = 0; i < CIC_N_BYTES; i++)
      dst[i] = src[i];
}

/* =========================
   Packing / sign extension
   ========================= */

// Sign-extend a 10-bit signed value stored in the lower 10 bits of raw
static inline int16_t sign_extend_10(uint16_t raw10) {
   raw10 &= 0x03FFu;      // keep 10 bits
   if (raw10 & 0x0200u) { // sign bit (bit 9)
      raw10 |= 0xFC00u;   // extend to 16-bit signed
   }
   return (int16_t)raw10;
}

// Convert a signed 16-bit sample into cic_word_t (two's complement), little-endian
// For CIC_WORD_BITS=24: bytes [0]=LSB ... [2]=sign-extension byte
static inline void mp_from_i16(cic_word_t out, int16_t x) {
   out[0] = (uint8_t)(x & 0xFF);
   out[1] = (uint8_t)((x >> 8) & 0xFF);

   // Fill remaining high bytes with sign extension
   uint8_t fill = (x < 0) ? 0xFF : 0x00;
   for (uint8_t i = 2; i < CIC_N_BYTES; i++)
      out[i] = fill;
}

/* =========================
   Public API
   ========================= */

// Initialize CIC decimator state
static inline void CICDecimator_init(CICDecimator* cic) {
   memset(cic, 0, sizeof(*cic));
}

// Check if a new output sample is available
static inline uint8_t CICDecimator_isAvailable(const CICDecimator* cic) {
   return cic->available;
}

// Copy newest output into caller buffer - clears "available" flag.
static inline void CICDecimator_readOutput(CICDecimator* cic, cic_word_t out) {
   mp_copy(out, cic->y);
   cic->available = 0;
}

/**
 * Process one input sample.
 *
 * Input convention:
 *   - in: 10-bit signed value in lower 10 bits of uint16_t (two's complement)
 *     e.g. -1 => 0x3FF, -512 => 0x200, +511 => 0x1FF
 */
static inline void CICDecimator_process(CICDecimator* cic, uint16_t in) {
   // Convert 10-bit signed to internal word width
   cic_word_t xw = { 0 };
   int16_t x     = sign_extend_10(in);
   mp_from_i16(xw, x);

   /* ----- Integrator section @ Fs ----- */
   mp_add(cic->integrator[0], xw);
   for (uint8_t s = 1; s < CIC_N; s++) {
      mp_add(cic->integrator[s], cic->integrator[s - 1]);
   }

   /* ----- Decimate by R ----- */
   cic->decim_ctr++;
   if (cic->decim_ctr < (uint16_t)CIC_R) {
      return;
   }
   cic->decim_ctr = 0;

   /* ----- Comb section @ Fs/R ----- */
   // Start with integrator output
   mp_copy(cic->y, cic->integrator[CIC_N - 1]);

   for (uint8_t stage = 0; stage < CIC_N; stage++) {
      // delayed = delay_line[M-1]
      cic_word_t delayed = { 0 };
      mp_copy(delayed, cic->comb_delay[stage][CIC_M - 1]);

      // shift delay line: [i] = [i-1]
      for (int i = (int)CIC_M - 1; i > 0; i--) {
         mp_copy(cic->comb_delay[stage][(uint8_t)i], cic->comb_delay[stage][(uint8_t)(i - 1)]);
      }

      // push current sample into delay_line[0]
      mp_copy(cic->comb_delay[stage][0], cic->y);

      // y = y - delayed
      mp_sub(cic->y, delayed);
   }

   cic->available = 1;
}
