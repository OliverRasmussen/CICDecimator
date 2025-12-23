CC      := clang
CFLAGS  := -std=c11 -O2 -Wall -Wextra -Wpedantic
LDFLAGS :=

BUILD_DIR := build
BIN       := $(BUILD_DIR)/cic_cli

SRC_DIR := src
SRCS    := $(SRC_DIR)/cic_cli.c
OBJS    := $(SRCS:%.c=$(BUILD_DIR)/%.o)


PYTHON := python3

VEC_DIR := tests/vectors
VECTORS := impulse.txt step.txt sine.txt rand.txt

.PHONY: all clean vectors test plots run_impulse run_step run_sine run_rand

all: $(BIN)

$(BUILD_DIR)/src/cic_cli.o: src/cic_config.h src/cic_decimator.h

$(BIN): $(OBJS)
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) $^ -o $@ $(LDFLAGS)

$(BUILD_DIR)/%.o: %.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

vectors:
	$(PYTHON) tests/gen_vectors.py

test: $(BIN) vectors
	@echo "Running bit-exact verification on all vectors..."
	@for v in $(VECTORS); do \
		echo "=== $$v ==="; \
		$(PYTHON) python/verify_bitexact.py $$v; \
	done
	@echo "Done."

plots:
	$(PYTHON) python/analyze_cic.py

run_impulse: $(BIN)
	$(BIN) $(VEC_DIR)/impulse.txt tests/out_c.txt

run_step: $(BIN)
	$(BIN) $(VEC_DIR)/step.txt tests/out_c.txt

run_sine: $(BIN)
	$(BIN) $(VEC_DIR)/sine.txt tests/out_c.txt

run_rand: $(BIN)
	$(BIN) $(VEC_DIR)/rand.txt tests/out_c.txt

clean:
	rm -rf $(BUILD_DIR) tests/out_c.txt tests/vectors
