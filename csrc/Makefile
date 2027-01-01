CC      ?= gcc
CFLAGS  ?= -O2 -std=c11 -Wall -Wextra -fno-fast-math -ffp-contract=off
LDLIBS  ?= -lm
BUILD   := build

all: $(BUILD)/exhaustive $(BUILD)/selftest $(BUILD)/bench $(BUILD)/selftest_fast $(BUILD)/bench2 $(BUILD)/bench3 $(BUILD)/selftest_v1 $(BUILD)/bench_v1 $(BUILD)/selftest_v14

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/%: %.c bzt.c bzt.h | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $< bzt.c $(LDLIBS)

$(BUILD)/selftest_fast: selftest_fast.c bzt.c bzt_fast.c | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $< bzt.c bzt_fast.c $(LDLIBS)

$(BUILD)/bench2: bench2.c bzt.c bzt_fast.c | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $< bzt.c bzt_fast.c $(LDLIBS)

# the AVX2 kernel is the only target allowed to raise the ISA level; the f32 baseline loop in
# the same binary is compiled with the same flags, so the comparison stays fair
$(BUILD)/exhaustive: exhaustive.c bzt.c bzt_fast.c | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $< bzt.c bzt_fast.c $(LDLIBS)

$(BUILD)/selftest_v1: selftest_v1.c bzt.c bzt_fast.c | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $< bzt.c bzt_fast.c $(LDLIBS)

$(BUILD)/bench_v14: bench_v14.c bzt.c bzt_fast.c | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $< bzt.c bzt_fast.c $(LDLIBS)

$(BUILD)/bench_v1: bench_v1.c bzt.c bzt_fast.c | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $< bzt.c bzt_fast.c $(LDLIBS)

$(BUILD)/selftest_v14: selftest_v14.c bzt.c bzt_fast.c | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $< bzt.c bzt_fast.c $(LDLIBS)

$(BUILD)/bench3: bench3_avx2.c bzt.c bzt_fast.c | $(BUILD)
	$(CC) $(CFLAGS) -mavx2 -o $@ $< bzt.c bzt_fast.c $(LDLIBS)

check: all
	@echo '== encoder vectors vs the Python implementation =='
	@python3 gen_vectors.py | $(BUILD)/selftest
	@echo '== exhaustive decode over all 2^32 codes, v1.4 formats, every code checked (writes results/v1.4/exhaustive_v14.csv) =='
	@python3 ../benchmarks/exhaustive.py --stride 1
	@echo '== v1.4 hybrid vectors (A21H14 / A21H14_N9) vs Python =='
	@python3 gen_vectors_v14.py | $(BUILD)/selftest_v14
	@echo '== fast path vs reference: 16k vectors + 1.6e6 random doubles =='
	@python3 gen_vectors.py | $(BUILD)/selftest_fast
	@echo '== AVX2 decode kernel vs scalar, bit-exact =='
	@$(BUILD)/bench3
	@echo '== v1: C hybrid encoder/decoder vs Python, N=7 and N=9 =='
	@python3 gen_vectors_v1.py | $(BUILD)/selftest_v1

bench: $(BUILD)/bench
	@$(BUILD)/bench --csv > ../results/speed_native.csv

bench-text: $(BUILD)/bench
	@$(BUILD)/bench

clean:
	rm -rf $(BUILD)

.PHONY: all check bench bench-text clean
