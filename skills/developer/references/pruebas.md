# Qué cuenta como cada nivel de prueba

Los cuatro niveles vienen del código de aplicación. En infraestructura existen igual, con otro nombre. Usa la herramienta que el proyecto ya tenga; si no hay ninguna, propón la más simple en el plan.

| Dónde | Unitario | Integración | End-to-end | Funcional |
|---|---|---|---|---|
| Backend | Una función o clase, sin red ni disco | Con la base de datos o la cola de verdad, en local o en contenedor | Una petición entra por la API y se mira el resultado final | El criterio que pidió la persona, con sus datos de ejemplo |
| Frontend | Un componente con sus propiedades | El componente con el estado y las llamadas simuladas en la red | Un navegador recorre la pantalla | Lo que el usuario tiene que poder hacer, también con teclado |
| Docker o Podman | El Dockerfile pasa su analizador | La imagen se construye y arranca con un usuario que no es root | El contenedor responde como lo hará en el ambiente, con sus variables | Hace lo que pidió la persona, y se detiene bien |
| Kubernetes | El manifiesto es válido contra el esquema de la versión del clúster | `kubectl diff` o `--dry-run=server` contra un clúster de prueba | Se despliega ahí y las sondas pasan | El servicio responde y se puede volver atrás |
| Workflow de CI | La sintaxis pasa su analizador, y los scripts del paso corren solos en local | El job corre en una rama de prueba | Un PR de prueba que debe pasar y otro que debe fallar | Frena lo que la persona quería frenar, y nada más |
| Terraform | `fmt` y `validate` pasan | `plan` en un ambiente de pruebas muestra solo los recursos que cambiaste | La persona aplica en pruebas y el servicio responde | Lo que pidió se ve en el recurso, y la vuelta atrás está probada |
| Migración de datos | La transformación con casos raros | Sobre una copia pequeña con la forma real | Migrar, usar la aplicación y volver atrás | Los totales coinciden antes y después |

Cuándo un nivel no aplica: cuando no hay nada de ese tipo que ejecutar, por ejemplo end-to-end en una función que todavía nadie llama. «Es un cambio chico» no es un motivo.

## Comando pendiente

Si no se puede correr desde aquí, deja el comando completo para PowerShell y qué se espera ver:

```powershell
cd C:\ruta\al\repositorio
python -m pytest tests\test_pago.py -q
```

Escribe la ruta real del repositorio, no la del ejemplo.
