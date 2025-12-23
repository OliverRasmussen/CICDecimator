#pragma once

// CIC parameters

#ifndef CIC_N
#define CIC_N 2 // Number of integrator and comb stages (filter order)
#endif

#ifndef CIC_R
#define CIC_R 128 // Decimation factor
#endif

#ifndef CIC_M
#define CIC_M 1 // Differential delay
#endif

#ifndef CIC_WORD_BITS
#define CIC_WORD_BITS 24 // Word width for internal state / output
#endif
