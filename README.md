# File Review Desktop

Validador de escritorio para cruzar el 631 y el 536. Los archivos se leen en el equipo de quien ejecuta la aplicación.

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
3. Recorre la tabla o usa **Buscar** para ir a un número de operación. El verde indica que los valores coinciden y el rojo que son distintos.

Pasa el mouse sobre **sin pareja** o **sin pareja única** para leer qué cuenta cada texto. Con el teclado, usa **Tab** para llegar al contador y **Esc** para cerrar la ayuda.

### Qué se compara

El cruce busca el mismo documento, contrato y unidad de captura. Si encuentra una sola pareja, compara los campos que reconoce para esa unidad y que vienen en los dos archivos.

Los saldos previos se comparan como referencia cuando el deudor tiene una sola operación en ambos archivos y se encuentra un registro previo único con la misma fecha de formalización.

## Preparar una versión de Windows

1. Ejecuta manualmente **Build Windows app** desde `main` una vez integrado el cambio.
2. Descarga el ZIP **FileReviewDesktop-Windows** de la ejecución y prueba el ejecutable con archivos ficticios.
3. Crea una versión en **Releases** con una etiqueta de versión sobre el mismo commit que compiló la ejecución. Adjunta `FileReviewDesktop.exe` y `FileReviewDesktop.exe.sha256`.

## Contribuir

Crea una rama corta desde `main` para cada cambio. Usa un nombre como `feature/file-picker`, `fix/startup` o `docs/usage`. Abre un pull request hacia `main` con un resumen y los pasos para comprobar el cambio.

Revisa el diff antes de subirlo y mantén los archivos de trabajo, los datos y las credenciales fuera de Git. Espera a que la comprobación de Windows pase antes de integrar con **Squash and merge**. GitHub elimina la rama remota después de integrar el cambio.
