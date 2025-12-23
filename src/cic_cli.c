#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

#include "cic_decimator.h"

static int32_t word_to_i32(const uint8_t* w, uint8_t n_bytes) {
   // little-endian byte array -> sign-extended int32
   uint32_t u = 0;
   for (uint8_t i = 0; i < n_bytes; i++) {
      u |= ((uint32_t)w[i]) << (8u * i);
   }

   // sign-extend from top bit of last byte
   if (w[n_bytes - 1] & 0x80u) {
      // fill upper bits with 1s
      uint32_t mask = 0xFFFFFFFFu << (8u * n_bytes);
      u |= mask;
   }
   return (int32_t)u;
}

int main(int argc, char* argv[]) {
   if (argc != 3) {
      printf("Usage: %s input_file output_file\n", argv[0]);
      printf(" input_file: file containing line-separated signed integer values in range [-512, 511]\n");
      printf(" output_file: file to write decimated signed output values to (one per line)\n");
      return 1;
   }

   FILE* fin = fopen(argv[1], "r");
   if (!fin) {
      perror("Error opening input file");
      return 1;
   }

   FILE* fout = fopen(argv[2], "w");
   if (!fout) {
      perror("Error opening output file");
      fclose(fin);
      return 1;
   }

   CICDecimator cic;
   CICDecimator_init(&cic);

   uint32_t line = 0;
   int input_i   = 0;

   cic_word_t y = { 0 };

   printf("Processing input samples from %s...\n", argv[1]);

   while (fscanf(fin, "%d", &input_i) == 1) {
      line++;

      // validate 10-bit signed range
      if (input_i < -512 || input_i > 511) {
         fprintf(stderr, "Invalid input at line %lu: %d (expected [-512..511]). Aborting.\n", (unsigned long)line, input_i);
         fclose(fin);
         fclose(fout);
         return 1;
      }

      // Convert signed value to 10-bit two's complement representation:
      // -1 => 0x3FF, -512 => 0x200, +511 => 0x1FF
      uint16_t raw10 = (uint16_t)input_i & 0x03FFu;

      CICDecimator_process(&cic, raw10);

      if (CICDecimator_isAvailable(&cic)) {
         CICDecimator_readOutput(&cic, y);
         int32_t out_i = word_to_i32(y, CIC_N_BYTES);
         fprintf(fout, "%ld\n", (long)out_i);
      }
   }

   fclose(fin);
   fclose(fout);

   printf("Processing complete.\n");
   printf("Input samples read: %lu\n", (unsigned long)line);
   printf("Output written to %s\n", argv[2]);

   return 0;
}
