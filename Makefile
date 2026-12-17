CC ?= cc
CFLAGS ?= -O2 -std=c11 -Wall -Wextra -Wpedantic
CPPFLAGS ?= -Iinclude
AR ?= ar

PREFIX ?= /usr/local
DESTDIR ?=

TARGET = ecc
LIB = libecc.a
OBJ = ecc.o

all: $(TARGET)

$(OBJ): src/ecc.c include/ecc.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -c src/ecc.c -o $@

$(LIB): $(OBJ)
	$(AR) rcs $@ $^

$(TARGET): src/ecc_cli.c $(LIB) include/ecc.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -o $@ src/ecc_cli.c $(LIB)

tests/test_ecc: tests/test_ecc.c $(LIB) include/ecc.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -o $@ tests/test_ecc.c $(LIB)

tests/fuzz_ecc: tests/fuzz_ecc.c $(LIB) include/ecc.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -o $@ tests/fuzz_ecc.c $(LIB)

test: tests/test_ecc tests/fuzz_ecc $(TARGET)
	./tests/test_ecc
	./tests/fuzz_ecc
	sh ./tests/test_cli.sh

fuzz: tests/fuzz_ecc
	./tests/fuzz_ecc

sanitize:
	$(CC) -O1 -g -std=c11 -Wall -Wextra -Wpedantic \
		-fsanitize=address,undefined -fno-omit-frame-pointer \
		$(CPPFLAGS) -o tests/test_ecc_san tests/test_ecc.c src/ecc.c
	./tests/test_ecc_san
	$(CC) -O1 -g -std=c11 -Wall -Wextra -Wpedantic \
		-fsanitize=address,undefined -fno-omit-frame-pointer \
		$(CPPFLAGS) -o tests/fuzz_ecc_san tests/fuzz_ecc.c src/ecc.c
	./tests/fuzz_ecc_san

install: $(TARGET) $(LIB) include/ecc.h
	install -d $(DESTDIR)$(PREFIX)/lib $(DESTDIR)$(PREFIX)/include \
		$(DESTDIR)$(PREFIX)/bin
	install -m 644 $(LIB) $(DESTDIR)$(PREFIX)/lib/libecc.a
	install -m 644 include/ecc.h $(DESTDIR)$(PREFIX)/include/ecc.h
	install -m 755 $(TARGET) $(DESTDIR)$(PREFIX)/bin/ecc

shared: libecc.so

libecc.so: src/ecc.c include/ecc.h
	$(CC) $(CFLAGS) $(CPPFLAGS) -fPIC -shared -o $@ src/ecc.c

clean:
	rm -f $(TARGET) $(LIB) $(OBJ) libecc.so \
		tests/test_ecc tests/fuzz_ecc tests/test_ecc_san tests/fuzz_ecc_san

.PHONY: all test fuzz sanitize install shared clean
