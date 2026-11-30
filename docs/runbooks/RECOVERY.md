# Recuperación

En un clon del repositorio abrir AGENTS.md, ejecutar `python3 tools/bootstrap.py` y recuperar el issue y la evidencia de la tarea activa. Si el remoto falta, usar ROADMAP.md para las tareas provisionales. Validar el clon con CMake y CTest antes de modificar el núcleo. Registrar el siguiente paso en PROJECT_STATE.yaml y guardar un commit coherente. Relanzar el trabajo desde ese commit.

GitHub Actions ejecuta validaciones. La invocación entre sesiones de un agente requiere una integración autenticada y probada. Mantener la ejecución de agentes manual hasta verificar ese mecanismo.
