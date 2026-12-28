#pragma once
#include <stdint.h>
#define W 256
#define N (W*W)
typedef struct {float notch,spot,crease,radius;} Scores;
void init_vision(void);
int inspect_image(const uint8_t *rgb,Scores *scores);
int check_interior(int radius);
