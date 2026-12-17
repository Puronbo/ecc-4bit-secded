import sys

from setuptools import Extension, setup

extra_compile_args = [] if sys.platform == "win32" else ["-std=c11", "-O2"]

setup(
    ext_modules=[
        Extension(
            "_native",
            sources=["src/ecc.c"],
            include_dirs=["include"],
            extra_compile_args=extra_compile_args,
        )
    ]
)
