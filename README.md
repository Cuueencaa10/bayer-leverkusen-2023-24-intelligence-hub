# Bayer Leverkusen 2023/24 Intelligence Hub

Aplicación interactiva desarrollada con Streamlit para analizar la temporada 2023/24 del Bayer Leverkusen en Bundesliga mediante la integración de datos de rendimiento y contexto competitivo.

El proyecto corresponde a la Tarea 8 del Módulo 8: Creación y Despliegue de Aplicaciones en Streamlit.

---

## 1. Objetivo

La aplicación combina dos fuentes de datos independientes para responder a preguntas de análisis de rendimiento desde una interfaz interactiva.

Las dos páginas analíticas principales son:

- **Temporada**: estudia si los resultados obtenidos por Bayer Leverkusen estuvieron respaldados por su rendimiento subyacente.
- **Partido / Jugador**: permite analizar un partido concreto y comparar el rendimiento individual de sus jugadores con su referencia estacional.

La página de acceso funciona como capa independiente de autenticación y no se considera una página analítica.

---

## 2. Funcionalidades principales

La aplicación incluye:

- autenticación mediante usuario y contraseña;
- gestión del estado de sesión con `st.session_state`;
- navegación protegida mediante `st.Page` y `st.navigation`;
- menú lateral dinámico;
- dos páginas analíticas;
- integración visible de dos fuentes de datos en cada página;
- tablas interactivas;
- gráficos con Altair;
- filtros y selectores dinámicos;
- métricas de rendimiento de equipo y jugador;
- comparación entre rendimiento real y esperado;
- generación de informes PDF;
- botón de impresión;
- descarga de PDFs adaptados a la selección activa;
- caché de datos con Streamlit;
- acceso SQLite en modo de solo lectura;
- consumo de OpenLigaDB mediante API;
- fallback local de OpenLigaDB;
- y arquitectura modular por capas.

---

## 3. Fuentes de datos

### StatsBomb Open Data

<img src="assets/statsbomb_logo.png" alt="StatsBomb" width="220">

El logotipo se utiliza exclusivamente como atribución de la fuente de datos.

Se utiliza como fuente principal de métricas de rendimiento.

La cobertura productiva comprende los 34 partidos disputados por Bayer Leverkusen en Bundesliga 2023/24.

Los datos transformados necesarios para la aplicación se almacenan en una base SQLite productiva.

### OpenLigaDB

Se utiliza como fuente independiente para aportar:

- jornada;
- rival;
- condición de local o visitante;
- marcador;
- resultado;
- y secuencia de goles.

La aplicación intenta utilizar la API y dispone además de un fallback JSON local para mantener la funcionalidad cuando el servicio remoto no esté disponible.

La integración entre StatsBomb y OpenLigaDB se realiza mediante un índice puente previamente validado.

---

## 4. Arquitectura

La aplicación sigue una separación modular de responsabilidades.

Estructura principal:

    app.py
    |
    +-- pages/
    |   +-- login.py
    |   +-- season.py
    |   +-- match_player.py
    |
    +-- controllers/
    |   +-- season_controller.py
    |   +-- match_player_controller.py
    |
    +-- models/
    |   +-- sqlite_model.py
    |   +-- openligadb_model.py
    |
    +-- common/
    |   +-- auth.py
    |   +-- config.py
    |   +-- pdf_generator.py
    |   +-- report_actions.py
    |
    +-- data/
    |   +-- database/
    |   +-- processed/
    |   +-- raw/openligadb/
    |
    +-- .streamlit/
        +-- config.toml

Flujo principal:

    pages
      |
      v
    controllers
      |
      v
    models
      |
      v
    fuentes de datos

Los componentes comunes de autenticación, configuración e informes se mantienen separados de las páginas analíticas.

---

## 5. Payload de datos de producción

La aplicación necesita únicamente los siguientes archivos:

    data/database/bayer_leverkusen_2023_24.sqlite

    data/processed/indice_partidos_bayer_2023_24.csv

    data/raw/openligadb/bl1_2023.json

El resto de archivos raw, eventos intermedios, datos StatsBomb 360, outputs diagnósticos y materiales de desarrollo no forman parte del runtime productivo.

---

## 6. Requisitos

Runtime objetivo:

    Python 3.14

Dependencias directas:

    streamlit==1.61.1
    pandas==3.0.5
    altair==6.2.2
    requests==2.34.2
    reportlab==5.0.0
    python-dotenv==1.2.2

Las dependencias se encuentran declaradas en:

    requirements.txt

También se mantiene:

    requeriment.txt

como copia académica idéntica para respetar la nomenclatura solicitada en el enunciado de la actividad.

`sqlite3` no aparece como dependencia externa porque forma parte de la biblioteca estándar de Python.

---

## 7. Instalación local

Crear un entorno virtual:

    python -m venv .venv

Activarlo en PowerShell:

    .\.venv\Scripts\Activate.ps1

Instalar las dependencias:

    python -m pip install -r requirements.txt

---

## 8. Configuración de autenticación

La aplicación utiliza dos variables de entorno:

    AUTH_USERNAME
    AUTH_PASSWORD

En desarrollo local se cargan desde:

    .env

mediante `python-dotenv`.

El archivo `.env` está excluido del repositorio mediante `.gitignore`.

La carga utiliza `override=False`, por lo que las variables de entorno proporcionadas externamente tienen prioridad sobre el archivo local.

En el entorno desplegado, las mismas variables podrán configurarse de forma segura mediante el sistema de Secrets de Streamlit Community Cloud.

La aplicación no contiene credenciales literales dentro de `common/auth.py` y genera un error explícito cuando las variables necesarias no están disponibles.

---

## 9. Credenciales académicas

Para la evaluación de la actividad se utiliza el contrato de acceso solicitado:

    Usuario: admin
    Contraseña: admin

Estas credenciales corresponden exclusivamente a la aplicación académica de demostración.

---

## 10. Ejecución

Desde la raíz del proyecto:

    python -m streamlit run app.py

Con el intérprete del entorno virtual del proyecto:

    .\.venv\Scripts\python.exe -m streamlit run app.py

---

## 11. Página Temporada

La página Temporada integra contexto competitivo de OpenLigaDB y métricas de equipo derivadas de StatsBomb.

Incluye filtros por:

- intervalo de jornadas;
- rival;
- condición local o visitante;
- resultado.

Entre los indicadores presentados se encuentran:

- partidos;
- puntos;
- goles;
- xG;
- xGA;
- balance xG;
- xPoints;
- diferencia puntos - xPoints;
- diferencia goles - xG;
- Field Tilt;
- PPDA.

También incorpora gráficos de evolución, tablas de detalle y trazabilidad de las dos fuentes.

La pregunta analítica central es:

**¿Los resultados del Bayer Leverkusen estuvieron respaldados por su rendimiento subyacente?**

Las interpretaciones de la aplicación son descriptivas y no implican causalidad.

---

## 12. Página Partido / Jugador

Esta página permite seleccionar:

- partido;
- mínimo de minutos;
- métrica por 90;
- jugador.

Integra el contexto y la secuencia de goles de OpenLigaDB con métricas individuales procedentes de StatsBomb.

La comparación utiliza:

- rendimiento del partido;
- referencia estacional;
- ranking del encuentro;
- y umbrales explícitos de elegibilidad.

El umbral estacional utilizado para comparaciones por 90 es de al menos 450 minutos.

El umbral de partido es interactivo y tiene un valor inicial de 30 minutos.

Cuando ningún jugador alcanza el mínimo seleccionado, la aplicación muestra un estado vacío controlado y no genera un informe incoherente.

---

## 13. Metodología analítica

Las transformaciones y métricas utilizadas por la aplicación proceden de una fase previa de ingeniería y validación.

Entre las decisiones metodológicas principales se encuentran:

- coordenadas StatsBomb de 120 x 80;
- portería rival situada en (120, 40);
- último tercio a partir de x >= 80;
- delimitación del área mediante x >= 102 y 18 <= y <= 62;
- progresión basada en reducción de distancia a portería;
- exclusión de determinadas reanudaciones en métricas territoriales de pase;
- finalización de pase mediante la variable validada `is_complete`;
- Field Tilt basado en pases completados live-ball con destino x >= 80;
- PPDA calculado mediante el contrato metodológico definido para el proyecto;
- High Recovery mediante recuperaciones no ofensivas con x >= 80;
- xA vinculado mediante `assisted_shot_id`;
- xGChain y xGBuildup construidos por partido, posesión y equipo finalizador;
- y xPoints mediante una distribución de Poisson-binomial exacta.

StatsBomb 360 no forma parte del runtime productivo.

Las definiciones metodológicas se mantienen congeladas una vez validadas para garantizar consistencia entre ingeniería de datos, aplicación e informes.

---

## 14. Caché y acceso a datos

Las consultas productivas utilizan mecanismos de caché de Streamlit para evitar cargas innecesarias.

La base SQLite:

- se abre mediante conexiones de corta duración;
- se utiliza en modo de solo lectura;
- activa `PRAGMA query_only`;
- no mantiene una conexión global persistente;
- y utiliza una firma basada en tamaño y fecha de modificación para invalidar correctamente la caché cuando cambia el archivo.

Los DataFrames resultantes se cachean mediante `st.cache_data`.

Los datos de OpenLigaDB también se cachean y disponen de fallback local.

---

## 15. Informes PDF e impresión

Las dos páginas analíticas permiten:

- abrir el diálogo de impresión del navegador;
- y descargar un informe PDF generado dinámicamente.

Los PDFs se construyen a partir del estado actual de los filtros y selectores, por lo que no son documentos estáticos.

### Temporada

El nombre del documento incorpora el intervalo de jornadas seleccionado.

Ejemplo:

    bayer_leverkusen_2023_24_temporada_j10_j20.pdf

### Partido / Jugador

El nombre incorpora:

- jornada;
- `player_id`;
- métrica;
- mínimo de minutos.

Ejemplo:

    bayer_leverkusen_2023_24_j31_player_33401_xg_per90_min30.pdf

Los documentos incorporan las fuentes utilizadas y la información necesaria para mantener trazabilidad sobre la selección analizada.

---

## 16. Portabilidad

El código productivo:

- no contiene rutas absolutas locales;
- utiliza rutas relativas al proyecto;
- mantiene la configuración de Streamlit independiente del sistema operativo;
- y separa las credenciales del código fuente.

La configuración actual de Streamlit es deliberadamente mínima:

    [theme]
    base = "light"

No se fuerzan puertos ni direcciones de servidor dentro de `config.toml`.

---

## 17. Limitaciones

La cobertura StatsBomb utilizada corresponde a los 34 partidos de Bayer Leverkusen en Bundesliga 2023/24 y no constituye una base completa de todos los eventos de la competición.

OpenLigaDB se utiliza como fuente de contexto competitivo y no sustituye las métricas de rendimiento derivadas de StatsBomb.

Las interpretaciones mostradas en la aplicación son descriptivas y no implican relaciones causales.

El estado de autenticación pertenece a la sesión activa de Streamlit y puede reiniciarse al establecer una nueva sesión de navegador.

La disponibilidad de OpenLigaDB puede depender de un servicio remoto; por ello se incorpora un fallback JSON local.

---

## 18. Despliegue

La aplicación se encuentra desplegada públicamente en Streamlit Community Cloud.

**Aplicación pública:**

https://bayer-leverkusen-2023-24-intelligence-app.streamlit.app/

El despliegue utiliza la rama `main` del repositorio, `app.py` como punto de entrada y las variables de autenticación configuradas mediante el sistema de Secrets de Streamlit Community Cloud.

La versión desplegada fue validada funcionalmente comprobando autenticación, navegación, ambas páginas analíticas, filtros, fuentes de datos, generación de PDF, impresión, cierre de sesión y protección del contenido sin autenticar.

---

## 19. Reproducibilidad

Antes de la entrega final se realizará una auditoría integral que incluirá:

- instalación limpia de dependencias;
- ejecución local;
- validación de las dos fuentes;
- autenticación;
- navegación;
- filtros;
- tablas;
- gráficos;
- informes;
- impresión;
- caché;
- fallback OpenLigaDB;
- despliegue público;
- y revisión del paquete final de entrega.

Los archivos de dependencias mantienen versiones explícitas para facilitar la reproducción del entorno validado.

---

## 20. Contexto académico

Proyecto desarrollado para:

**Máster en Python Avanzado Aplicado al Deporte**

**Módulo 8: Creación y Despliegue de Aplicaciones en Streamlit**

**Tarea 8: Creación de una Aplicación Interactiva con Streamlit**

Aplicación:

**Bayer Leverkusen 2023/24 Intelligence Hub**
