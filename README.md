# File Review Desktop

Aplicación de escritorio para cruzar el 631 y el 536 o generar un 631 a partir de un 536. Los archivos se procesan en el equipo de quien ejecuta la aplicación.

## Descargar para Windows

Descarga [FileReviewDesktop.exe](https://github.com/PinedaS/file-review-desktop-app/releases/latest/download/FileReviewDesktop.exe) y ábrelo en Windows de 64 bits. No hace falta instalar Python.

## Ejecutar

Requiere Python 3.12 con Tkinter. Desde la carpeta del proyecto:

```sh
python app.py
```

## Comparar operaciones

1. Carga el 631 y el 536 del mismo corte.
2. Pulsa **Cruzar 631 y 536**.
3. En **Mostrar**, elige **Inconsistencias** para ver las filas rojas o **Coincidencias** para ver las verdes. **Todos** recupera la tabla completa.

Usa **Buscar** para localizar una operación dentro del filtro seleccionado. Si el número se repite, revisa la cédula y la oficina para distinguir los créditos. El resumen cuenta las operaciones del cruce completo.

### Qué se compara

El cruce busca el mismo documento, contrato y unidad de captura. Si encuentra una sola pareja, compara los campos que reconoce para esa unidad y que vienen en los dos archivos.

Los saldos previos se comparan como referencia cuando el deudor tiene una sola operación en ambos archivos y se encuentra un registro previo único con la misma fecha de formalización.

## Generar un 631

1. Abre la pestaña **Generar archivo 631** y selecciona el 536.
2. Pulsa **Generar 631** y elige dónde guardar el TXT.

El resultado es un 631 parcial de 64 campos separados por punto y coma. Se completan los campos que se pueden reconstruir con el mapeo disponible. Los demás quedan vacíos.

El prefijo de oficina se completa con `00`, el que traen los dos archivos 631 de referencia. Los importes de saldo previo y provisiones quedan vacíos porque el 536 no permite reconstruir con certeza sus valores en el 631.

## Publicar una nueva versión en GitHub

1. Ejecuta manualmente **Build Windows app** desde `main` una vez integrado el cambio.
2. Descarga el ZIP **FileReviewDesktop-Windows** de la ejecución y prueba el ejecutable con archivos ficticios.
3. Crea una versión en **Releases** con una etiqueta de versión sobre el mismo commit que compiló la ejecución. Adjunta `FileReviewDesktop.exe` y `FileReviewDesktop.exe.sha256`.
