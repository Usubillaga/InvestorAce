---
name: resumen-accion
description: "Tarjeta-resumen de una sola página en español (PNG + PDF) sobre los últimos resultados de una acción, en el formato que pidió el usuario: titular con un giro en rojo, tabla de resultados con variación anual en píldoras verde/roja, recuadro de guía, gráfico de barras de ingresos de tres trimestres, tres conclusiones y pie con fuentes. Úsala SIEMPRE que el usuario pregunte por una acción o empresa cotizada en español («¿qué tal Salesforce?», «resúmeme NVDA», «cómo le fue a Adobe», «dame la infografía de CRM», «y Upstart?», «analiza GitLab»), cuando mande capturas de resultados de otras cuentas para comentarlas, o cuando pida «la tarjeta», «el resumen» o «una infografía» de una acción, aunque no diga «tarjeta». Para informes largos de varias páginas o deep dives sigue usando el informe completo; esta es la versión de un vistazo, y puede acompañarlos."
---

# Resumen de una acción en una tarjeta

El usuario quiere ver de un vistazo cómo le fue a una empresa en su último trimestre, en español, con el aspecto de las infografías que comparte en redes, pero con cifras de verdad. La tarjeta tiene siempre la misma estructura, para que sepa dónde mirar. La plantilla está fija en `scripts/build_card.py`: tú solo rellenas un JSON.

## Por qué las cifras deben salir de la fuente primaria

Las infografías de redes que el usuario reenvía suelen tener errores. La de Salesforce T3 FY27 ponía 11,0 mil M$ de ingresos en el T2, cuando el comunicado dice 11.345 M$. Además, marcaba con ✓ verde una caída del 33 % del flujo de caja. Una tarjeta que copie esos fallos le hace tomar decisiones con datos falsos. Por eso:

- Ingresos, beneficio, BPA, flujo de caja, deuda y guía salen del comunicado de la empresa (8-K EX-99.1, 6-K) o del 10-Q/10-K. Cómo encontrarlos rápido está en `references/fuentes.md`.
- El consenso de analistas solo aparece si citas la fuente, y lleva * de "no verificado".
- Lo que derives tú (crecimiento orgánico, una cifra de un trimestre por diferencia) se dice en `notas`.
- Si una cifra no se puede comprobar, no entra. Es mejor una fila menos que una fila dudosa.

## Cómo construir la tarjeta

1. **Identifica el último trimestre publicado** y su fecha. Si el usuario solo da el ticker, se refiere al último trimestre.
2. **Reúne los datos** de la fuente primaria (ver `references/fuentes.md`): el trimestre actual, el mismo trimestre del año anterior y el trimestre anterior (para el gráfico), la guía, la cotización y, si la hay, la reacción tras la publicación. Si estás en el repositorio InvestorAce, añade la lectura del modelo (etiqueta, nota y umbral de compra) del último build en `history/runs/`.
3. **Encuentra el giro.** El titular tiene dos partes: lo que dice el titular de la empresa (negro) y lo que lo matiza (rojo). Busca lo que explica la reacción de la acción: una guía débil, el BPA inflado por recompras, el flujo de caja cayendo, el crecimiento orgánico menor que el publicado, una partida extraordinaria. Si de verdad no hay matiz, el giro en rojo puede ser el riesgo principal.
4. **Elige 5–7 filas** de resultados, las que cuentan la historia. Ingresos siempre. Luego lo que explique el giro: beneficio neto GAAP si diverge del ajustado, flujo libre de caja, deuda, cartera contratada (cRPO, backlog), márgenes, clientes. Cada fila lleva valor y variación anual con tono: `pos` verde, `neg` rojo, `neu` gris.
5. **Tres conclusiones**, una por idea, con su tono real. Una caída es `neg` aunque la empresa la presente bien; una buena noticia con pega es `neu`. Que el color diga la verdad es lo que hace útil la tarjeta.
6. **Escribe el JSON** con la forma de `examples/crm-t3-fy27.json`, que es un ejemplo completo y verificado. Formato español: separador de miles con punto, decimales con coma, "US$ 11.630 M", "+13%".
7. **Genera y renderiza:**
   ```bash
   python3 scripts/build_card.py datos.json tarjeta.html
   node scripts/render.cjs tarjeta.html <salida>   # crea <salida>.png (2x) y <salida>.pdf
   ```
   Si `render.cjs` avisa de que el contenido sobresale, acorta textos o quita una fila: la tarjeta es de una sola página por diseño. `render.cjs` usa Playwright de Node, porque el de Python puede no estar instalado.
8. **Mira el PNG** antes de entregarlo: textos cortados, valores partidos en dos líneas, colores que no cuadran con el sentido de la cifra.
9. **Entrega** el PNG (para compartir) y el PDF. En el repositorio InvestorAce, guárdalos en `earnings/<ticker>-resumen-<aaaa-mm-dd>.{png,pdf}` junto con el JSON, para que se publiquen con la web. Acompáñalos de 3–5 líneas en español con etiquetas de confianza ([Seguro]/[Probable]/[Suposición]), empezando por lo incómodo.

## Campos del JSON

| Campo | Qué es |
|---|---|
| `ticker`, `sigla`, `empresa`, `periodo`, `color` | Cabecera e insignia. `color` es el acento: un color propio del sector, sin logos ni marcas de la empresa |
| `titular`, `giro` | Las dos líneas del título, la segunda en rojo |
| `reaccion` | `{cambio, tono, detalle}`: movimiento de la acción tras los resultados, con su momento (fuera de hora o sesión siguiente) |
| `resultados` | 5–7 filas `{icono, nombre, detalle?, valor, var, tono}`. Iconos: ingresos, suscripciones, beneficio, margen, cartera, caja, flujo, deuda, acciones, clientes, dividendo |
| `guia` | `{titulo, filas:[{icono, nombre, valor}]}`, máximo 3 filas, valores cortos |
| `grafico` | `{titulo, unidad, barras:[{etiqueta, valor, texto}] (3), cambio, tono}`: mismo trimestre del año anterior, trimestre anterior y actual |
| `claves` | Exactamente 3 `{texto, tono}`, una línea o dos cortas cada una |
| `investorace` | Opcional, `{etiqueta, nota, umbral, nota_extra}` del último build |
| `fuentes`, `notas` | Pie: documentos usados y cifras derivadas o no verificadas |

## Marca

La tarjeta lleva la marca de InvestorAce. No copies nombres, logos ni cuentas de los creadores de las imágenes que el usuario reenvía, ni logos de las empresas: la insignia con el ticker cumple esa función sin usar marcas ajenas.
