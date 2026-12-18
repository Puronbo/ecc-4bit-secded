/*
 * Windows support for the command-line tool.
 *
 * The CLI moves binary data through stdin and stdout. Windows text mode
 * changes line endings, so switch both streams to binary mode before main
 * runs. Windows rename() also fails when the target file exists, which
 * breaks in-place repair; replace the target instead.
 */
#ifdef _WIN32

#include <fcntl.h>
#include <io.h>
#include <stdio.h>
#include <windows.h>

__attribute__((constructor)) static void ecc_cli_win_init(void) {
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
}

int rename(const char *old_path, const char *new_path) {
    return MoveFileExA(old_path, new_path, MOVEFILE_REPLACE_EXISTING) ? 0 : -1;
}

#else

typedef int ecc_cli_win_unused;

#endif
