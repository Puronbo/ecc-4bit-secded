CC ?= cc
CXX ?= c++
CFLAGS ?= -O2 -std=c11 -Wall -Wextra -Wpedantic
CPPFLAGS ?= -Iinclude
AR ?= ar

PREFIX ?= /usr/local
DESTDIR ?=
FUZZ_TIME ?= 10

TARGET = ecc
LIB = libecc.a
OBJ = ecc.o

all: $(TARGET)

$(OBJ): src/ecc.c include/ecc.h src/ecc4_tables.h src/ecc64_tables.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -c src/ecc.c -o $@

$(LIB): $(OBJ)
	$(AR) rcs $@ $^

$(TARGET): src/ecc_cli.c src/ecc_cli_win.c $(LIB) include/ecc.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -o $@ src/ecc_cli.c src/ecc_cli_win.c $(LIB)

tests/test_selftest: tests/test_selftest.c src/ecc_selftest.c $(LIB) include/ecc.h include/ecc_selftest.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -o $@ tests/test_selftest.c src/ecc_selftest.c $(LIB)

tests/test_ecc: tests/test_ecc.c $(LIB) include/ecc.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -o $@ tests/test_ecc.c $(LIB)

tests/fuzz_ecc: tests/fuzz_ecc.c $(LIB) include/ecc.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -o $@ tests/fuzz_ecc.c $(LIB)

tests/test_stream: tests/test_stream.c $(LIB) include/ecc.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -o $@ tests/test_stream.c $(LIB)

tests/test_vectors: tests/test_vectors.c tests/vectors_generated.h $(LIB) include/ecc.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -o $@ tests/test_vectors.c $(LIB)

tests/fuzz_libfuzzer: tests/fuzz_ecc.c src/ecc.c include/ecc.h src/ecc64_tables.h
	clang -g -O1 -std=c11 -Wall -Wextra -Wpedantic \
		-fsanitize=fuzzer,address,undefined -DECC_LIBFUZZER \
		$(CPPFLAGS) -o $@ tests/fuzz_ecc.c src/ecc.c

tests/test_cpp: tests/test_cpp.cpp $(LIB) include/ecc.h include/ecc.hpp
	$(CXX) -O2 -std=c++11 -Wall -Wextra -Wpedantic $(CPPFLAGS) \
		-o $@ tests/test_cpp.cpp $(LIB)

tools/bench_ecc: tools/bench_ecc.c $(LIB) include/ecc.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -o $@ tools/bench_ecc.c $(LIB)

test: tests/test_ecc tests/test_stream tests/test_selftest tests/fuzz_ecc tests/test_vectors $(TARGET)
	./tests/test_ecc
	./tests/test_stream
	./tests/test_selftest
	./tests/fuzz_ecc
	./tests/test_vectors
	sh ./tests/test_cli.sh

test-vectors: tests/test_vectors
	./tests/test_vectors

test-vectors-js:
	node tests/test_vectors.mjs

vectors-header:
	python3 tools/gen_vectors_header.py tests/vectors.json > tests/vectors_generated.h

test-cpp: tests/test_cpp
	./tests/test_cpp

fuzz: tests/fuzz_ecc
	./tests/fuzz_ecc

libfuzzer: tests/fuzz_libfuzzer
	./tests/fuzz_libfuzzer -max_total_time=$(FUZZ_TIME)

bench: tools/bench_ecc
	./tools/bench_ecc

sanitize:
	$(CC) -O1 -g -std=c11 -Wall -Wextra -Wpedantic \
		-fsanitize=address,undefined -fno-omit-frame-pointer \
		$(CPPFLAGS) -o tests/test_ecc_san tests/test_ecc.c src/ecc.c
	./tests/test_ecc_san
	$(CC) -O1 -g -std=c11 -Wall -Wextra -Wpedantic \
		-fsanitize=address,undefined -fno-omit-frame-pointer \
		$(CPPFLAGS) -o tests/fuzz_ecc_san tests/fuzz_ecc.c src/ecc.c
	./tests/fuzz_ecc_san

install: $(TARGET) $(LIB) include/ecc.h include/ecc.hpp
	install -d $(DESTDIR)$(PREFIX)/lib $(DESTDIR)$(PREFIX)/include \
		$(DESTDIR)$(PREFIX)/bin
	install -m 644 $(LIB) $(DESTDIR)$(PREFIX)/lib/libecc.a
	install -m 644 include/ecc.h $(DESTDIR)$(PREFIX)/include/ecc.h
	install -m 644 include/ecc.hpp $(DESTDIR)$(PREFIX)/include/ecc.hpp
	install -m 755 $(TARGET) $(DESTDIR)$(PREFIX)/bin/ecc

shared: libecc.so

libecc.so: src/ecc.c include/ecc.h src/ecc64_tables.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -fPIC -shared -o $@ src/ecc.c

deb: $(TARGET)
	sh packaging/build_deb.sh

clean:
	rm -f $(TARGET) $(LIB) $(OBJ) libecc.so \
		tests/test_ecc tests/test_selftest tests/fuzz_ecc tests/test_ecc_san tests/fuzz_ecc_san \
		tests/test_stream tests/test_vectors tests/fuzz_libfuzzer tests/test_cpp tools/bench_ecc
	rm -rf dist

.PHONY: all test test-cpp test-vectors test-vectors-js vectors-header fuzz libfuzzer bench sanitize install shared deb clean
