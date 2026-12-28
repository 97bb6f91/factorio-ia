# Aviso de cambios (Apache 2.0, apartado 4.b)

Este mod es una **obra derivada**. Todos los archivos `.lua` de esta carpeta son archivos modificados respecto a los originales.

- Original: calculadora web de Kirk McDonald, <https://github.com/KirkMcDonald/kirkmcdonald.github.io> (Copyright 2015-2024 Kirk McDonald, Apache 2.0).
- Bifurcación de la que parte: <https://github.com/anthfgreco/factorio-calculator> (Apache 2.0).

Qué cambia respecto a esos proyectos:

- Está reescrito en Lua para funcionar dentro de Factorio 2.1. La web es JavaScript.
- Las recetas, máquinas y tecnologías se leen de la partida abierta, con sus mods, en vez de venir en archivos de datos.
- La interfaz, los diagramas y los textos en español e inglés son nuevos.
- `scripts/state.lua` distingue un fluido de un objeto con el mismo nombre y no parte letras con acento al recortar textos.
- La elección de máquinas tiene en cuenta lo que ya está investigado.

La licencia completa está en `LICENSE` y los créditos en `NOTICE`. No hay relación con Wube Software ni con los autores originales, ni lo han aprobado.
