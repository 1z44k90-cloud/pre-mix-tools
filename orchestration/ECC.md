# ECC en PITCH

ECC 2.2.3, commit 4adeee6732a12d1540f49a4d50a38ce8c97f9a53 de https://github.com/affaan-m/everything-claude-code. Se importa la capacidad verification-loop y su manifiesto con licencia MIT. Codex CLI 0.172.0-alpha.2, en un perfil temporal aislado, devolvió verification-loop con enabled=true mediante app-server skills/list para el checkout del proyecto. Esta comprobación cubre descubrimiento local. Los hooks y el arranque desatendido requieren evidencia propia.

Para aplicar el procedimiento a este núcleo se compila con CMake, se ejecuta CTest y se revisan los logs de las dos plataformas en CI. Registrar el resultado con el SHA de la revisión en el issue correspondiente antes de elegir la siguiente tarea.
