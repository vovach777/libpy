# LibPy

Единый Python-рантайм C (libc, stdio, libm, TLSF-аллокатор, PyELF) и канонические C/POSIX-хедеры для компиляторов `pcc` (Python target), `cpyast` и `otcc_py`.

## Установка для разработки

```bash
pip install -e .
```

После этого `import libpy` работает из любой директории без ручного `PYTHONPATH`, а путь к C-хедерам доступен через `libpy.include_dir()`:

```bash
python3 -c "import libpy; print(libpy.include_dir())"
```

## Структура

- `libpy/` — модули рантайма:
  - `stdio.py` — `printf`/`v*printf`-форматтер, буферизованный `FILE*`, raw fd I/O
  - `libc.py` — `sscanf`, `time.h`, `unistd.h`/`fcntl.h`, строки, `strto*`, `qsort`, `longjmp`, `errno`
  - `libm.py` — C99/glibc x86-64 математика (`±0`, `±inf`, `NaN`, `errno`)
  - `alloc.py` — TLSF O(1)-аллокатор кучи с немедленным слиянием
  - `process.py` — общий singleton-рантайм процесса (`FlatMemory`, `ProcessRuntime`)
  - `bundle.py` — tree-shaker для автономных однофайловых `.py`
  - `pyelf.py` — версионно-независимый статический архив `.pyelf` и загрузчик
  - `include/` — единые C/POSIX-хедеры под Python-ABI (`stdio.h`, `stdlib.h`, `errno.h`, `fcntl.h`, `setjmp.h`, `unistd.h`, `sys/types.h`, `sys/time.h` и др.)
- `tools/` — генераторы вшитых дампов для standalone-режимов `pcc` (`gen_pcc_libpy.py`) и `otcc_py` (`gen_otcc_libpy.py`)
- `tests/test_libpy.py` — автономный набор тестов

## Тесты

```bash
python3 tests/test_libpy.py
```
