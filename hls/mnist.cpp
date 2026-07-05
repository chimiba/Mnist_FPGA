#include <hls_math.h>

#define IN_SIZE   784
#define HIDD_SIZE 4
#define OUT_SIZE  10

// Précision 32 bits (FLOAT standard)
typedef float data_t;

void mon_rtl_spatial(
    data_t X[IN_SIZE],
    data_t W1[HIDD_SIZE][IN_SIZE],
    data_t B1[HIDD_SIZE],
    data_t W2[OUT_SIZE][HIDD_SIZE],
    data_t B2[OUT_SIZE],
    data_t SM_PROB[OUT_SIZE]
) {
    #pragma HLS PIPELINE II=1

    // ========================================================
    // CORRECTION : INTERDICTION STRICTE DES DSP
    // On cible les opérateurs C++ standard (mul, add, div)
    // Vitis HLS appliquera la contrainte "fabric" au type float
    // ========================================================
    #pragma HLS BIND_OP op=mul impl=fabric
    #pragma HLS BIND_OP op=add impl=fabric
    #pragma HLS BIND_OP op=sub impl=fabric
    #pragma HLS BIND_OP op=div impl=fabric

    // ========================================================
    // DESTRUCTION DES BRAMS (Accès totalement parallèle)
    // ========================================================
    #pragma HLS ARRAY_PARTITION variable=X complete
    #pragma HLS ARRAY_PARTITION variable=W1 complete dim=0
    #pragma HLS ARRAY_PARTITION variable=B1 complete
    #pragma HLS ARRAY_PARTITION variable=W2 complete dim=0
    #pragma HLS ARRAY_PARTITION variable=B2 complete
    #pragma HLS ARRAY_PARTITION variable=SM_PROB complete

    data_t hidden[HIDD_SIZE];
    #pragma HLS ARRAY_PARTITION variable=hidden complete
    data_t exps[OUT_SIZE];
    #pragma HLS ARRAY_PARTITION variable=exps complete

    // ========================================================
    // COUCHE 1 : TOUT DÉROULÉ (UNROLL)
    // ========================================================
    L1_NEURONS: for (int i = 0; i < HIDD_SIZE; i++) {
        #pragma HLS UNROLL

        data_t sum = B1[i];

        L1_PIXELS: for (int j = 0; j < IN_SIZE; j++) {
            #pragma HLS UNROLL
            sum += X[j] * W1[i][j];
        }
        hidden[i] = (sum > (data_t)0) ? sum : (data_t)0;
    }

    // ========================================================
    // COUCHE 2 : TOUT DÉROULÉ (UNROLL)
    // ========================================================
    data_t esum = (data_t)0;

    L2_NEURONS: for (int k = 0; k < OUT_SIZE; k++) {
        #pragma HLS UNROLL

        data_t sum = B2[k];

        L2_HIDDEN: for (int m = 0; m < HIDD_SIZE; m++) {
            #pragma HLS UNROLL
            sum += hidden[m] * W2[k][m];
        }
        // Calcul exponentiel
        exps[k] = hls::exp(sum);
        esum += exps[k];
    }

    // ========================================================
    // SOFTMAX : TOUT DÉROULÉ (UNROLL)
    // ========================================================
    SM_DIV: for (int k = 0; k < OUT_SIZE; k++) {
        #pragma HLS UNROLL
        SM_PROB[k] = exps[k] / esum;
    }
}
