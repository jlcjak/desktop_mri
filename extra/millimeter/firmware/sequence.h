/* mm-2 uses the unchanged 36 mT RP2040 console. All times integral us. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
enum {
    SYS_MHZ=132, ADC_MHZ=22, FIRST_US=256, GUARD_US=210,
    MAX_TAU=2600, MAX_T90=90, MAX_PRE_US=600, MAX_POST_US=600,
    MIN_TR_US=100000, TRAIN_MIN_TR_US=250000,
    ECHO_GAP_US=1400, TRAIN_SIDE_US=140, TRAIN_MAX_TAU=4000,
    TRAIN_MAX_WIDTH=60, TRAIN_MAX_COUNT=24, TAIL_US=90,
    MAX_SHOT_US=40800, MAX_PEAK=21120,
    RX_WORDS=((TRAIN_MAX_COUNT*2*TRAIN_SIDE_US+TAIL_US)*ADC_MHZ+3)/4,
    RF_WORDS=6400, GATE_WORDS=MAX_SHOT_US/10+1, WINDOW_WORDS=2*TRAIN_MAX_COUNT+1
};
enum mode { NOISE=0, TUNE=1, FID=2, ECHO=3, TRAIN=4 };
typedef struct {
    int mode, hz, width, tau, t, a, phase, pre, post, echoes;
} shot_t;
typedef struct {
    uint32_t tx[RF_WORDS],gate[GATE_WORDS],window[WINDOW_WORDS];
    int rf_words,gate_words,window_words,rx_words,centre_us,first_sample,count,duration_us;
    uint32_t dds_step;
} plan_t;
bool compile_plan(const shot_t *s, plan_t *p);
uint32_t frame_check(const uint8_t *buf, int n);
uint8_t step_pattern(unsigned index);

