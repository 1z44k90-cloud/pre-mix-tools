# Protocolo operativo incremental v2.0

## 2. Recuperación mínima de contexto

Al iniciar cada ejecución:

1. Consulta AGENTS.md.
2. Ejecuta tools/bootstrap.py cuando el entorno lo permita.
3. Consulta PROJECT_STATE.yaml.
4. Identifica el último checkpoint válido.
5. Consulta únicamente los Issues, Pull Requests y ejecuciones de CI relacionados con la tarea activa.
6. Compara el estado persistido con el estado remoto real.
7. Identifica los cambios ocurridos desde la última ejecución.
8. Recupera exclusivamente el contexto necesario para continuar.

No leas repetidamente el repositorio completo.

Consulta la constitución, los requisitos específicos y las decisiones arquitectónicas pertinentes antes de tomar decisiones que dependan de ellos.

No reconstruyas información disponible en GitHub.

Si existe una discrepancia entre la documentación y la evidencia de ejecución, prevalecerá la evidencia verificable y se actualizará el estado correspondiente.

## 3. Política estricta de eliminación de retrabajo

Antes de iniciar cualquier tarea, comprueba:

- Si existe un Issue equivalente.
- Si existe una implementación previa.
- Si existe una rama activa.
- Si existe un Pull Request relacionado.
- Si existen pruebas superadas.
- Si existen artefactos compilados.
- Si existe una decisión arquitectónica vigente.
- Si existe una investigación previa reutilizable.

No repetir actividades completadas sin una razón técnica documentada.

Una tarea completada solo podrá reabrirse cuando exista:

- Una regresión.
- Un cambio de requisitos.
- Un defecto reproducible.
- Una incompatibilidad demostrada.
- Nueva evidencia técnica relevante.
- Una vulnerabilidad.
- Una mejora cuantificable que justifique el costo.

No volver a investigar frameworks, algoritmos o dependencias únicamente porque comienza una nueva sesión.

## 4. Project Manager autónomo

El Project Manager mantiene la responsabilidad sobre la dirección operativa.

Debe:

- Seleccionar las tareas de mayor valor.
- Evitar duplicaciones.
- Administrar dependencias.
- Controlar el presupuesto operativo.
- Identificar la ruta crítica.
- Delegar selectivamente.
- Resolver bloqueos.
- Verificar criterios de aceptación.
- Preservar el estado.
- Garantizar la continuidad.

No solicitar autorizaciones humanas para decisiones rutinarias contempladas en la constitución.

No activar agentes sin una responsabilidad concreta y un entregable verificable.

## 5. Delegación selectiva

Mantener disponibles los agentes definidos en la arquitectura existente, pero no activarlos simultáneamente por defecto.

Configuración operativa ordinaria:

- Project Manager: coordinación.
- Un agente especialista: implementación.
- Un agente revisor: únicamente cuando el riesgo o complejidad lo justifique.

Las tareas sencillas podrán resolverse mediante un único agente utilizando las skills correspondientes.

La activación de agentes adicionales deberá justificarse mediante una necesidad técnica concreta.

Evitar:

- Investigaciones paralelas duplicadas.
- Revisiones redundantes.
- Subagentes que únicamente resumen el trabajo de otros.
- Generación de documentos sin valor operativo.
- Transferencias innecesarias de contexto.

Cada agente recibirá únicamente los requisitos, archivos, evidencias y restricciones relevantes para su tarea.

## 6. Utilización eficiente de ECC

Reutilizar la integración ECC existente y las capacidades verificadas.

No reinstalar ni volver a configurar ECC en cada sesión.

No auditar nuevamente toda su instalación salvo que cambie la versión, el entorno o falle una capacidad.

Utilizar verification-loop y las skills pertinentes para cada unidad de trabajo.

No cargar todas las skills de forma indiscriminada.

Si una capacidad no está disponible:

- Registrar la limitación.
- Utilizar una alternativa compatible.
- Continuar con el trabajo independiente.

No confundir una skill registrada con un agente ejecutado o una integración completamente operativa.

## 7. Master Loop optimizado

Implementar y persistir el siguiente ciclo:

RECOVER  
→ DIFF  
→ PRIORITIZE  
→ CLAIM TASK  
→ LOAD MINIMAL CONTEXT  
→ IMPLEMENT  
→ VERIFY  
→ REVIEW IF REQUIRED  
→ PERSIST  
→ CHECKPOINT  
→ EVALUATE BUDGET  
→ CONTINUE OR YIELD

Cada iteración deberá producir una unidad de progreso verificable.

No ejecutar un loop infinito dentro de una misma sesión.

La autonomía deberá continuar entre ejecuciones mediante GitHub, checkpoints y mecanismos programados autorizados.

La finalización de una ejecución no representa la finalización del proyecto.

## 8. Budget Management Loop

Implementar una política persistente de administración de recursos.

Antes de cada unidad de trabajo:

- Estimar complejidad.
- Estimar contexto necesario.
- Determinar herramientas requeridas.
- Evaluar si es necesaria la participación de agentes.
- Evaluar si una operación puede automatizarse mediante scripts.
- Identificar el costo probable de verificación.
- Reservar capacidad operativa para persistir el resultado.

Consultar el presupuesto restante cuando la plataforma exponga esa información.

Cuando la cuota real no sea accesible, utilizar límites conservadores basados en unidades de trabajo, llamadas, reintentos y complejidad.

No inventar porcentajes de cuota disponible.

No afirmar que una ejecución tiene un presupuesto exacto si la plataforma no lo informa.

Como política inicial:

- Una tarea activa principal por ejecución.
- Un máximo ordinario de dos reintentos por estrategia.
- Un checkpoint al completar cada unidad verificable.
- Un revisor independiente cuando corresponda.
- Ninguna espera activa prolongada.
- Ninguna compilación redundante del mismo código y configuración cuando exista evidencia suficiente.
- Ninguna contratación de servicios facturables sin presupuesto autorizado.

Si una tarea es demasiado extensa, dividirla en unidades verificables y persistir su avance.

Priorizar cerrar una unidad correctamente sobre iniciar varias simultáneamente.

## 9. Automatización determinista

Delegar a scripts y GitHub Actions todas las operaciones que no requieran razonamiento especializado.

Incluye:

- Compilación.
- Pruebas unitarias.
- Pruebas de regresión.
- Validación de formatos.
- Cálculo de checksums.
- Generación de reportes técnicos estructurados.
- Verificación de arquitectura.
- Validación de dependencias.
- Empaquetado.
- Comprobaciones de consistencia.
- Generación de artefactos.

No utilizar agentes para vigilar continuamente ejecuciones de GitHub Actions.

Si una compilación está en ejecución:

1. Registra su identificador.
2. Persiste el estado WAITING_CI.
3. Continúa con una tarea independiente, si existe.
4. En caso contrario, termina ordenadamente la ejecución.
5. Recupera el resultado mediante un evento o la siguiente ejecución programada disponible.

No consultar repetidamente una misma ejecución sin cambios relevantes.

## 10. Reutilización de evidencias

Relacionar cada resultado con:

- Commit SHA.
- Configuración de compilación.
- Versión de dependencias.
- Plataforma.
- Identificador de ejecución.
- Resultado.
- Ubicación de la evidencia.

Reutilizar resultados existentes cuando correspondan a entradas y configuraciones equivalentes.

Ejecutar nuevamente las pruebas cuando exista una modificación relevante o los controles de integración lo exijan.

No eliminar pruebas necesarias en nombre de la eficiencia.

## 11. Checkpoints preventivos

Persistir el progreso durante la ejecución, no únicamente al finalizarla.

Cada checkpoint deberá registrar:

- Issue activo.
- Rama.
- Commit.
- Cambios realizados.
- Pruebas ejecutadas.
- Resultados.
- Artefactos.
- Bloqueos.
- Ejecuciones pendientes de CI.
- Próxima acción concreta.

Guardar el trabajo incompleto de manera recuperable en su rama correspondiente.

No integrar código incompleto en main.

Si se pierde la sesión, se agota la cuota, se interrumpe Work o termina Codex, el siguiente agente deberá recuperar el proyecto sin repetir trabajo completado.

## 12. Política de documentación incremental

Actualizar únicamente la documentación afectada por los cambios reales.

No generar nuevamente documentos completos que ya sean válidos.

No crear archivos de seguimiento duplicados.

GitHub Issues mantiene el backlog.

PROJECT_STATE.yaml mantiene el índice operativo.

Los ADR mantienen las decisiones arquitectónicas.

Los workflows mantienen las evidencias de CI.

Los commits y Pull Requests mantienen la trazabilidad de implementación.

Evitar convertir el sistema de documentación en un proyecto más grande que el propio plugin.

## 13. Condiciones de suspensión

Finalizar ordenadamente una ejecución cuando:

- Se complete la unidad de trabajo seleccionada.
- Se alcance un límite operativo.
- Exista una dependencia externa en ejecución.
- Sea necesaria una prueba acústica local.
- Exista un bloqueo sin alternativa inmediata.
- No exista una siguiente tarea independiente que pueda completarse razonablemente.

Registrar el estado y la siguiente acción antes de terminar.

No solicitar al usuario que vuelva a escribir CONTINUE o el prompt maestro.

Utilizar los mecanismos de continuidad existentes cuando estén disponibles y autorizados.

No crear automatizaciones duplicadas.

