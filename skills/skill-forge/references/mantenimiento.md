# Mantener una skill

Una skill envejece aunque nadie la toque: cambian el modelo, las herramientas y el trabajo de la persona. Mantenerla es revisar que siga ganando su lugar.

## Cuándo revisarla

- Llegó la fecha `revisar_el` del contrato, o venció una fuente.
- Cambió el modelo del agente. Actualiza `assets/modelo-de-prueba.json` y vuelve a pedir la línea base. Reglas que ayudaban al anterior pueden estorbar al nuevo. `mantener.py <carpeta> --modelo "<modelo actual>"` avisa si se midió con otro.
- Falló en un caso real, o alguien dejó de usarla. Si tu herramienta registra cuántas veces se activa cada skill, míralo ahí.

`python scripts/mantener.py <carpeta>` lo dice para una skill o para una carpeta con varias. Sale con código 1 si algo pide atención, así que se puede programar.

## Corregir un fallo

1. **Reprodúcelo.** Pide el mensaje exacto y lo que respondió. Sin eso, la corrección es una suposición.
2. **Agrégalo como caso** en `evals/`, sin datos reales, y confirma que falla.
3. **Encuentra la causa.** ¿No se activó? Es la descripción. ¿Se activó y no leyó una referencia? Es cómo la mencionas. ¿La leyó y la ignoró? Falta el motivo, o contradice otra regla. ¿Falló un script? Es código.
4. **Corrige el principio**, no el caso. Si la regla nueva solo sirve para este mensaje, todavía no la encontraste. Antes de agregar una línea, mira si basta con cambiar o quitar otra.
5. **Corre el caso nuevo y los viejos que toquen lo que cambió**, tres en total: una regla nueva puede romper lo que ya salía bien. Las respuestas sin la skill ya están guardadas. `puntuar_evals.py --guardar` nombra los que dejaron de pasar, y cada uno se explica antes de entregar.
6. **Sube la versión y entrega.**

## Agregar una capacidad

Es un encargo nuevo en chico: entrevista sobre lo que se agrega, investigación de cómo lo hacen los mejores (`references/oficio.md`), contrato aprobado y línea base con la versión actual, antes de editar. Si la skill es anterior a esa fase, su contrato pasa a `version_contrato` 3 en ese momento, con `oficio`, `trabaja_con` y `sirve_para`, y su `SKILL.md` gana la parte «Con qué trabaja». Renovar la fecha de revisión o corregir algo no lo pide. Si amplía el alcance, los permisos o los datos, cambia el contrato, y eso invalida la aprobación a propósito: la persona decide otra vez. Si la capacidad nueva es otro resultado, es otra skill.

## Versiones

En `metadata.version`:

| Cambio | Sube | Aprobación |
|---|---|---|
| Redacción o corrección que no cambia el alcance | 0.1.0 a 0.1.1 | Solo la de entrega; vale lo medido en la 0.1.0 |
| Capacidad nueva dentro del mismo objetivo | 0.1.0 a 0.2.0 | Contrato y entrega |
| Permisos, datos o resultado distintos | 0.x a 1.0.0, o el siguiente número mayor | Contrato y entrega, con lectura completa |

Una corrección no toca la descripción, no agrega archivos ni secciones, las instrucciones no crecen ni se achican más de 25 palabras, y ningún script cambia más de 15 líneas ni usa otra biblioteca. Si pasa de ahí, el script la trata como una versión nueva. Lo que el script no ve es un cambio de sentido del mismo largo: por eso `empaquetar.py` nombra los archivos que cambiaron, para que la persona los lea.

`forge/entrega.json` guarda la huella de cada archivo entregado. Una versión aprobada no se puede volver a empaquetar con otro contenido: hay que subir el número. Si `mantener.py` avisa de un cambio que nadie recuerda, averigua de dónde salió antes de usarla.

La carpeta original conviene tenerla en un repositorio Git, donde cada cambio queda con autor y motivo. El archivo `.skill` es solo la copia que se instala.

## Adoptar una skill que no nació aquí

Es una propia hecha a mano, o una de antes de la 0.6.0, con contrato de formato 1. Una de formato 1 ya entregada admite correcciones tal como está. Para agregarle algo, o si nunca tuvo contrato:

1. Copia la carpeta a tu lugar de trabajo y crea `forge/contrato.json` a partir de `assets/contrato.ejemplo.json`. La versión es la siguiente, no la actual.
2. Haz la entrevista. Lo que ya dice la skill se confirma, no se da por contestado.
3. Corre la versión actual como línea base y guárdala en `forge/linea_base.json`.
4. Pide el sí al contrato y sigue desde el paso 5. Como la skill ya estaba escrita, el registro dirá que el sí llegó tarde: es cierto. Díselo, y si lo acepta, `pasos.py --saltar orden`.

## Volver atrás

`empaquetar.py` guarda la versión previa en `anteriores/`. Si la nueva falla, reinstala esa y después investiga; no intentes arreglarla con la gente esperando. El caso que falló entra como prueba antes del siguiente intento.

## Podar

En cada revisión, corre los casos **sin** la skill. Si el modelo actual ya los pasa, retírala: cumplió su función. Si pasan casi todos, deja solo la parte que todavía aporta.

## Retirar

Avisa a quienes la usan, di qué la reemplaza, desinstálala y conserva la carpeta con sus casos. Los casos sirven para la siguiente.
