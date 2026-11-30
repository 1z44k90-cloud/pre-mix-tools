# PRE-MIX TOOLS

PITCH es el primer producto. El checkpoint inicial contiene la fundación del proyecto y el núcleo portable de paso directo.

```sh
python3 tools/bootstrap.py
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
ctest --test-dir build --output-on-failure
```

Consultar PROJECT_STATE.yaml para retomar el trabajo y docs/PROJECT_CHARTER.md para los requisitos.
