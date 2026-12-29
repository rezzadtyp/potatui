/* Each case mixes operations into one number. `check.wasm` and the native build must agree:
   clang --target=wasm32 -O1 -nostdlib -Wl,--no-entry -Wl,--export-all -o check.wasm check.c
   clang -O1 -DNATIVE -fwrapv -o check check.c -lm && ./check */
typedef unsigned u32; typedef unsigned long long u64; typedef signed char i8; typedef short i16;
#define N 12
static u32 seed;
static u32 rnd(void) { seed = seed * 1664525u + 1013904223u; return seed ^ (seed >> 13); }
static u32 table[256];
__attribute__((noinline)) static int fib(int n) { return n < 2 ? n : fib(n - 1) + fib(n - 2); }
static u32 add(u32 a, u32 b) { return a + b; } static u32 sub(u32 a, u32 b) { return a - b; }
static u32 mix(u32 a, u32 b) { return (a << (b & 31)) ^ (a >> (b & 7)); }
static u32 (*const fns[3])(u32, u32) = { add, sub, mix };
static int cmp(const void *a, const void *b) { return *(int *)a < *(int *)b ? -1 : *(int *)a > *(int *)b; }
static void sort(int *v, int n, int (*f)(const void *, const void *)) {
  for (int i = 1; i < n; i++) for (int j = i; j > 0 && f(&v[j - 1], &v[j]) > 0; j--) { int t = v[j]; v[j] = v[j - 1]; v[j - 1] = t; }
}
__attribute__((export_name("run"))) u64 run(int k) {
  seed = 12345u + (u32)k; u64 h = 1469598103934665603ull;
  #define H(x) (h = (h ^ (u64)(x)) * 1099511628211ull)
  for (int i = 0; i < 200; i++) {
    u32 a = rnd(), b = rnd() | 1; u64 A = ((u64)rnd() << 32) | a, B = ((u64)rnd() << 32) | b;
    switch (k) {
    case 0: H(a + b); H(a * b); H(a / b); H(a % b); H((int)a / (int)(b >> 3 | 1)); H((int)a % (int)(b >> 3 | 1)); break;
    case 1: H(A + B); H(A * B); H(A / B); H(A % (B >> 40 | 1)); H((long long)A / (long long)(B >> 9 | 1)); H((long long)A % (long long)(B >> 9 | 1)); break;
    case 2: H(a << (b & 31)); H((int)a >> (b & 31)); H(A >> (b & 63)); H((long long)A >> (b & 63)); H((a << 7) | (a >> 25)); H((A << 13) | (A >> 51)); break;
    case 3: H((int)a < (int)b); H(a < b); H((long long)A > (long long)B); H(A >= B); H((int)a <= (int)b); H((long long)A <= (long long)B); H(a > b); break;
    case 4: H((i8)a); H((i16)a); H((long long)(i8)a); H((long long)(int)a); H((u64)(unsigned char)b); break;
    case 5: H(__builtin_clz(a | 1)); H(__builtin_ctz(b)); H(__builtin_popcount(a)); H(__builtin_clzll(A | 1)); H(__builtin_ctzll(B)); H(__builtin_popcountll(A)); break;
    case 6: { double x = (double)(int)a / 1000.0, y = (double)b; float f = (float)x; H((long long)(x * y)); H((int)(f / 3.0f)); H((int)__builtin_floor(x)); H((int)__builtin_ceil(x)); H((int)__builtin_sqrt(y)); H((u32)(y / 7.0)); H(x < y); H((long long)(float)(A >> 2)); H((long long)(double)(long long)(A >> 1)); break; }
    case 7: H(fns[a % 3](a, b)); break;
    case 8: table[a & 255] = b; H(table[b & 255]); ((unsigned char *)table)[a & 1023] = b; ((i16 *)table)[b & 511] = a; H(((i8 *)table)[b & 1023]); break;
    case 9: H(fib(i % 15)); break;
    case 10: { int v[40]; for (int j = 0; j < 40; j++) v[j] = rnd(); sort(v, 40, cmp); for (int j = 0; j < 40; j += 7) H(v[j]); break; }
    case 11: { int s = 0; for (int x = 0; x < 30; x++) { if (x == (int)(a & 15)) continue; if (x > (int)(b & 31)) break; s = x & 1 ? s + x : s * 3; switch (x & 7) { case 1: s ^= 5; case 2: s += 2; break; case 5: s = -s; break; default: s--; } } H(s); break; }
    }
  }
  return h;
}
#ifdef NATIVE
#include <stdio.h>
int main(void) { for (int k = 0; k < N; k++) printf("%llu, ", run(k)); puts(""); }
#endif
