# Cambios

## 0.1.1

### Cambios de comportamiento
- Sin δy, la API devuelve `null` en `chi_squared`, `reduced_chi_squared` y `p_value`, e informa `residual_std`.
- Las expresiones personalizadas admiten solo números, `+ - * / **`, variables declaradas, `pi`, `e` y funciones matemáticas de un argumento, con un máximo de 200 caracteres. Se rechazan los exponentes mayores que 100, incluidos los anidados que multiplicados superan ese valor.
- Las unidades no admiten factores numéricos (salvo el 1 de `1/s`) ni exponentes encadenados o mayores que 100.
- El título y los nombres de columna de la exportación LaTeX se escapan: se escriben como texto.
- La interfaz muestra un error ante un valor no numérico, en lugar de tomarlo como 0 o descartarlo.
- El servidor admite por defecto solo los hosts locales.

### Errores corregidos
- El lector de fórmulas dejaba pasar construcciones que no son matemáticas y rechazaba nombres válidos como `evaluacion`.
- Sin δy se informaban un p-valor de 1 y un «χ² reducido» que no lo eran.
- El algoritmo de York continuaba aunque no hubiera convergido.
- δx y las columnas de incertidumbres incompletas se ignoraban sin avisar.
- Algunas fórmulas y unidades bloqueaban el servidor.
- Divisiones por cero, resultados complejos y valores extremos producían error 500 o resultados engañosos.
- El gráfico de residuos mostraba σ aunque no hubiera δy.

### Agregado
- Tiempo máximo de cálculo, límite de frecuencia, tamaño máximo de pedido y textos acotados (ver «Límites del servidor» en el README).
- Tests de regresión para cada corrección.
