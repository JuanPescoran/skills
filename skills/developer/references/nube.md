# Nube y clústeres

Un archivo se descarta. Un cambio aplicado en la nube, no: cuesta plata, puede tumbar un servicio y borrar el archivo no lo deshace. Por eso aquí se prepara y la persona, o su pipeline, aplica.

| Acción | Ejemplos | Quién |
|---|---|---|
| Escribir y validar | editar Terraform, `terraform fmt`, `terraform validate`, `kubectl apply --dry-run=client` | Tú |
| Mirar el estado | `terraform plan`, `kubectl get`, `kubectl diff`, ver el tamaño de un servidor | Tú, si la persona ya tiene la sesión abierta y es un ambiente de pruebas. En producción, pregunta antes |
| Ver configuración que puede traer claves | listar variables de una aplicación, `kubectl get secret`, `kubectl describe` de un pod con variables, `terraform show`, el archivo de estado | Nadie desde el chat: lo que sale queda guardado. Si hace falta saber si una variable existe, pide solo los nombres |
| Cambiar | `terraform apply`, `kubectl apply`, `az ... update`, «Guardar» en un portal, lanzar un despliegue | La persona |

**Un ambiente previo puede ser producción.** Si lo que sale de ahí es lo que usan los clientes, trátalo como producción aunque se llame preprod, staging o UAT. Si `proyecto.md` no lo dice, pregúntalo una vez y anótalo ahí.

Lo que dejas preparado, en la entrega:

```
Para aplicarlo:      <comando completo, con el ambiente a la vista>
Debes ver:           <cuántos recursos cambian y cuáles>
Si sale otra cosa:   no sigas
Para volver atrás:   <comando completo, y desde cuándo ya no se puede>
```

Si `terraform plan` muestra más cambios de los que hiciste, alguien tocó algo a mano o el estado está atrasado: es «nos vamos por las ramas». No propongas aplicar solo una parte para esquivarlo sin decir qué queda afuera.
