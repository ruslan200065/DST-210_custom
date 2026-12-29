#pragma once
namespace Lab {
bool active();
int frequency();
void stopOutput();
bool remote(int, int, int, int);
bool renew();
void release();
void tick();
bool control();
bool ratio(char*, unsigned, int, bool);
} // namespace Lab
