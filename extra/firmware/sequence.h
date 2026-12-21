#pragma once
#include <stdint.h>
#include <stdbool.h>
enum {
    SYS_MHZ=132, ADC_MHZ=22, FIRST_US=256, MAX_TAU=2600,
    MAX_T90=90, MAX_SHOT_US=6200, MAX_RF_US=3030, GUARD_US=210,
    MAX_PRE_US=600, MAX_POST_US=600, MIN_TR_US=100000,
    RX_WORDS=(MAX_SHOT_US*ADC_MHZ+3)/4,
    RF_WORDS=(MAX_RF_US*SYS_MHZ+31)/32, GATE_WORDS=MAX_SHOT_US/10+1
};
enum mode { NOISE=0, TUNE=1, FID=2, ECHO=3 };
typedef struct {
    int mode, hz, width, tau, t, a, phase, pre, post;
} shot_t;
typedef struct {
    uint32_t tx[RF_WORDS];
    uint32_t gate[GATE_WORDS];
    int rf_words, gate_words, rx_words, centre_us, first_sample, count, duration_us;
    uint32_t dds_step;
} plan_t;
bool compile_plan(const shot_t *s, plan_t *p);
uint32_t frame_check(const uint8_t *buf, int n);
uint8_t step_pattern(unsigned index);

