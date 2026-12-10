# SNES Super Everdrive Covers editor

**🇧🇷 [Português](README.md) · 🇺🇸 [English](README.en.md) · 🇪🇸 [Español](README.es.md)**

### 🎬 Video demonstration

<p align="center">
  <a href="https://www.youtube.com/watch?v=Dq482eQA1ss">
    <img src="video.png" width="720" alt="Watch the video: SNES covers with custom firmware">
  </a><br>
</p>
---

## 🇪🇸 Español

Firmware custom para el **Super EverDrive (clon) de SNES** que muestra la **carátula de cada juego** junto a la
lista de juegos, y la **SNES Cover Tools**, un programa para Windows que lee la tarjeta SD, encuentra las
carátulas de tus juegos, graba todo en la tarjeta e instala la firmware.

<p align="center"><img src="https://raw.githubusercontent.com/Guga-Tavinho/Tavinho-SNES-Covers/main/ferramenta.png" width="560" alt="Pantalla de la herramienta de carátulas"></p>

### Novedades respecto a la firmware original

| | Original | Custom |
|---|---|---|
| **Carátula** | — | Carátula a la derecha de la lista, hasta **120 colores** y sin parpadeo |
| **Formato de la carátula** | — | **Horizontal 128×96** o **vertical 96×128**, elegido **por juego** |
| **Nombre en la lista** | `001 Secret of Ma` + tamaño/`DIR` | Solo el nombre del juego (13 letras), sin número delante |
| **Nombre completo** | Solo desplazando con X/Y | **Barra gris** abajo con el nombre completo (hasta 60 letras) |
| **Número de página** | Abajo a la izquierda | En la **esquina derecha** |
| **← →** (cambiar página) | Mantiene la línea del cursor | Va al **primer juego de la página** |
| **Pantalla "about"** | Créditos del fabricante | Créditos de la custom + **teclas de acceso rápido** |


<p align="center"><img src="https://raw.githubusercontent.com/Guga-Tavinho/Tavinho-SNES-Covers/main/console_vertical.png" width="280" alt="Navegador con carátula vertical"> <img src="https://raw.githubusercontent.com/Guga-Tavinho/Tavinho-SNES-Covers/main/console_about.png" width="420" alt="Pantalla about"></p>

El resto de la consola funciona como en la firmware original: cargar juegos, partidas guardadas (SRAM), opciones,
actualización del OS, etc.

### Requisitos

- **Windows 10 u 11 (64 bits)** para la herramienta. No hace falta instalar nada (ni Python). Internet solo se
  necesita para descargar la firmware y las carátulas en línea.
- Un **Super EverDrive clon de SNES**. La firmware está hecha a partir del **OS v12** de ese cartucho.

### Descarga

- **SNES Cover Tools:** descarga **`SNES-Cover-Tools.exe`** en las [*Releases*](https://github.com/Guga-Tavinho/Tavinho-SNES-Covers/releases). Es un solo archivo: no hace
  falta instalar, solo abrirlo. El programa está en español, portugués e inglés.
- **Firmware:** la propia SNES Cover Tools descarga la versión más reciente y la copia a la tarjeta. Si prefieres
  hacerlo a mano, descarga `os-capas-….smc` de la release de firmware más reciente, en las [*Releases*](https://github.com/Guga-Tavinho/Tavinho-SNES-Covers/releases), y
  cópialo a la raíz de la tarjeta.

> Windows puede mostrar "Windows protegió su PC" (programa nuevo, sin firma digital). Haz clic en
> **Más información → Ejecutar de todas formas**.

### Cómo usar

La herramienta funciona igual que las herramientas de carátulas de Mega Drive y Master System: elige la tarjeta SD
arriba en la ventana y usa las páginas del menú de la izquierda.

**1. Instalar la firmware (una sola vez)**
1. En **Instalar firmware**, haz clic en **Instalar en la tarjeta**. El programa descarga la firmware de la release
   más reciente y la copia a la raíz de la tarjeta.
2. Pon la tarjeta en el Super EverDrive, enciende la consola y ve a **toolbox → update os**.
3. Elige el archivo **`os-capas-….smc`**, pulsa **Start** y confirma con **B (YES)**.
4. Espera a que termine (step1, step2, step3); la consola se reinicia sola.

Después, para cambiar o añadir carátulas basta con grabar de nuevo: no hace falta reinstalar la firmware.

**2. Poner las carátulas** (página **Mis juegos**)
- La lista muestra los juegos de la tarjeta (`.sfc`, `.smc`, `.fig`, `.swc`, también en subcarpetas) y cuáles ya
  tienen carátula.
- **Buscar carátulas en línea:** descarga las carátulas de la carpeta [`covers`](covers) de este repositorio, por el
  nombre del juego.
- **Buscar carátulas localmente:** usa las imágenes de una carpeta de tu ordenador (**PNG, JPG, BMP, GIF o WEBP**).
  El nombre de la imagen debe parecerse al de la ROM (ej.: `Super Metroid (Japan, USA).png`); las pequeñas
  diferencias (región, versión, `(Rev 1)`, `[!]`…) se asocian solas.
- **Elegir carátula…** o **Buscar en línea…:** elige la carátula de un solo juego.
- La vista previa muestra la **pantalla de la SNES** con la carátula ya convertida, igual que en la TV. Haz clic
  para ampliarla.

**3. Ajustar cada carátula** (botón **Ajustar carátula…**)

| Opción | Qué hace |
|---|---|
| **Formato** | Horizontal 128×96 (cajas americanas) o vertical 96×128 (cajas japonesas/europeas). |
| **Encuadre** | **Recortar** (llena la carátula), **estirar**, **encajar** (con bordes negros) o **manual** (arrastra el cuadro amarillo; la rueda del ratón acerca/aleja). |
| **Nitidez** (10–200%) | Realza contornos y letras al reducir la imagen. Por defecto, 70%. |

El formato por defecto de las carátulas sin ajuste propio está en **Grabar en la tarjeta**.

**4. Grabar** (página **Grabar en la tarjeta**)
1. Haz clic en **Grabar carátulas en la tarjeta**. Todas las carátulas van a un solo archivo, `SEVD\COVERS.BIN`; el
   archivo antiguo queda guardado en la carpeta de informes.
2. Pon la tarjeta en el Super EverDrive y navega por los juegos.

En la misma página:
- La tabla muestra cada carpeta con sus juegos y elementos, y avisa cuando pasa de 200 elementos.
- **Organizar juegos…** separa los juegos de una carpeta en subcarpetas por letra (`0-9`, `A`, `B`… o `A-B`,
  `C-D`…). Cada juego va con su partida guardada (`.srm`), y la carátula sigue valiendo.
- **Borrar carátulas sin juego** quita del `COVERS.BIN` las carátulas de juegos que ya no están en la tarjeta.
- En **Mis juegos** también se puede **borrar todas las carátulas** y **exportar la lista de juegos sin carátula**.

**5. Orden alfabético**

El OS del Super EverDrive ordena la lista solo por las **2 primeras letras** del nombre, y los juegos que empiezan
igual (varios "Super …") quedaban desordenados. La opción **Dejar los juegos en orden alfabético en la tarjeta**
(marcada por defecto) graba los archivos en un orden calculado para que la consola muestre la lista en **orden
alfabético completo**, con las carpetas primero, sin necesitar el FatSorter.
- Los archivos solo cambian de lugar dentro de la tarjeta: no se borra ni se copia nada.
- Funciona en tarjetas **FAT32** (o FAT16), el formato que usa el EverDrive.
- Si se retira la tarjeta a mitad, la próxima vez el programa avisa y devuelve los archivos a su lugar.

Las carátulas y elecciones se guardan en el PC, en `%LOCALAPPDATA%\SNES-Cover-Tools`.

### Botones en el navegador

| Botón | Acción |
|---|---|
| **B** | Abrir carpeta |
| **← →** | Página anterior / siguiente (va al inicio de la página) |
| **A** | Volver |
| **X / Y** | Desplazar un nombre largo en la lista |
| **Start** | Seleccionar archivo / carpeta |

### Limitaciones

- **Hasta 4.000 carátulas** por tarjeta (**3.851** si hay alguna carátula vertical).
- **Hasta 200 elementos por carpeta** (límite del OS original del cartucho).
- **Sin acentos:** la fuente de la consola no tiene letras acentuadas; aparecen como espacios.
- **Orden de la lista:** el OS original ordena solo por las **2 primeras letras**. La SNES Cover Tools graba
  los archivos en un orden que hace que la lista salga en orden alfabético completo (ver arriba).
- En la lista el nombre aparece con **13 letras**; en la barra, hasta **60 letras**.
- La carátula se encuentra por el **nombre del archivo de la ROM**. Si renombras una ROM, graba las
  carátulas de nuevo. ROMs con el mismo nombre en carpetas distintas comparten la carátula.
- Hecha y probada para el **Super EverDrive clon con OS v12**. Otras versiones/modelos no se probaron.

### Seguridad

- La firmware se instala con el **"update os" original** de la consola y solo escribe el área del OS principal.
  El **reserve OS** (sistema de recuperación) **nunca se modifica**.
- **Si algo sale mal:** enciende la consola **manteniendo X + A** para entrar en el *reserve OS* y reinstala la
  firmware original (`os-v12.smc`) desde **toolbox → update os**.
- Guarda una copia de la firmware original de tu cartucho.

### Créditos

- Firmware custom y herramienta: **Tavinho Games** —
  [Instagram](https://www.instagram.com/tavinho.games) ·
  [GitHub](https://github.com/Guga-Tavinho) ·
  [YouTube](https://www.youtube.com/@tavinho-games)
- OS original del Super EverDrive: **Krikzz** (I. Golubovskiy).

