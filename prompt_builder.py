"""Constructor de prompts optimizado para redacción pedagógica modular, libre de código duro."""

from __future__ import annotations

import random
from typing import Any
from models import Actividad
from validators import ValidationResult


def _cita_en_texto(url: str) -> str:
    """Cita parentética (Autor, año) tomada de los datos de referencia capturados en el sitio web."""
    try:
        from referencias import cita_en_texto
        return cita_en_texto(url)
    except Exception:
        return ""


class PromptBuilder:
    def __init__(
        self,
        directrices: dict[str, str],
        actividad: Actividad | None,
        estudiante: str,
        calificacion: float,
        criterios_evaluados: dict[str, Any],
        observaciones: str,
        es_error_formato: bool,
        es_plagio: bool,
        observaciones_textuales: bool,
        indice_estudiante: int,
    ) -> None:
        self.dirs = directrices
        self.actividad = actividad
        self.estudiante = estudiante.strip()
        self.calificacion = calificacion
        self.criterios_evaluados = criterios_evaluados
        self.observaciones = observaciones.strip()
        self.es_error_formato = es_error_formato
        self.es_plagio = es_plagio
        self.observaciones_textuales = observaciones_textuales
        self.indice_estudiante = indice_estudiante

    def count_tokens(self) -> int:
        return len(self.build()) // 4

    def validate(self) -> ValidationResult:
        res = ValidationResult()
        if not self.estudiante:
            res.add_error("El nombre del estudiante es obligatorio.")
        if not self.actividad:
            res.add_error("Debes seleccionar una actividad.")
        return res

    def preview(self) -> str:
        return self.build()

    def build(self) -> str:
        """Enrutador maestro: delega la construcción del prompt a la clase correspondiente."""
        if self.es_plagio:
            return _PlagiarismPrompt(self).build()
        if self.es_error_formato:
            return _FormatErrorPrompt(self).build()
        
        act_nombre = self.actividad.nombre.lower() if self.actividad else ""
        if "foro de integración" in act_nombre:
            return _ForumPrompt(self).build()
            
        return _NormalPrompt(self).build()


# ==========================================
# MÓDULOS DE PROMPTS INDEPENDIENTES
# ==========================================

class _BasePrompt:
    """Clase base que genera la configuración común para todos los prompts."""
    def __init__(self, pb: PromptBuilder):
        self.pb = pb
        self.n_act = pb.actividad.nombre if pb.actividad else "Actividad"
        self.prop_act = pb.actividad.proposito if pb.actividad else ""
        self.n_ase = pb.dirs.get("asesor_nombre", "Asesor").strip()
        self.r_ase = pb.dirs.get("asesor_rol", "Asesor virtual").strip()
        
        firmas_base = ["Cordialmente.", "Atentamente.", "Con afecto.", "Saludos cordiales.", "Saludos."]
        firma_per = pb.dirs.get("firma", "").strip()
        if firma_per and firma_per not in firmas_base:
            firmas_base.append(firma_per)
        self.firma_corta = random.choice(firmas_base)

    def get_system_prompt(self) -> str:
        prompt_sistema = self.pb.dirs.get(
            "prompt_sistema",
            f"Eres un {self.r_ase} empático y profesional llamado {self.n_ase}. Debes redactar una retroalimentación ÚNICA y PERSONALIZADA. Tienes PROHIBIDO repetir estructuras sintácticas entre un estudiante y otro."
        )
        prompt_sistema = prompt_sistema.replace("{asesor_nombre}", self.n_ase).replace("{asesor_rol}", self.r_ase)
        
        prompt_sistema += (
            f"\n\n[INSTRUCCIÓN INTERNA MÁXIMA — REGLAS INQUEBRANTABLES]:\n"
            f"1. IDIOMA: Escribe única y exclusivamente en español de México, con espacios correctos entre palabras. Prohibido usar caracteres asiáticos o inglés.\n"
            f"2. SALUDO OBLIGATORIO: Tienes ESTRICTAMENTE PROHIBIDO iniciar con '¡Hola!', '¡Saludos!', 'Buenos días' o cualquier otra frase. El ÚNICO inicio permitido es 'Apreciable, {self.pb.estudiante}.' sin nada más en ese renglón.\n"
            f"3. UNICIDAD: Esta es la retroalimentación número {self.pb.indice_estudiante} del lote. Varía el vocabulario y la longitud de los párrafos. Cero plantillas genéricas.\n"
            f"4. FIRMA: NO agregues tu nombre real ni el del asesor después de la despedida, el sistema lo hará automáticamente.\n"
            f"5. REGLA DE AGILIDAD (SIN BUCLES DE PENSAMIENTO): Si tienes capacidad de razonamiento interno (<think>), planea tu respuesta en menos de 150 palabras sin debatir reglas."
        )
        return prompt_sistema

    def get_criterios_formateados(self) -> str:
        crit_items = []
        for i, (k, v) in enumerate(self.pb.criterios_evaluados.items()):
            nivel_nombre = str(v.get("nivel", "")) if isinstance(v, dict) else str(v[0] if isinstance(v, (list, tuple)) and len(v) > 0 else v)
            nombre_crit = str(k).strip().capitalize()
            if nombre_crit.lower() in ["pensamiento", "pensamiento critico", "pensamiento crítico"]:
                nombre_crit = "Pensamiento crítico"
            crit_items.append(f"{i + 1}. Criterio {nombre_crit}: Nivel **{nivel_nombre}**.\n")
        return "".join(crit_items)


class _NormalPrompt(_BasePrompt):
    """Prompt exclusivo para actividades integradoras normales y proyectos.

    Carta narrativa que fusiona el machote unificado del asesor con el ejemplo institucional de
    retroalimentación formativa: saludo, introducción, fortaleza, área de oportunidad (solo si hay
    observaciones), pregunta de reflexión, invitación genérica a cuidar la escritura, recursos,
    despedida y firma. NO menciona criterios, dimensiones, niveles ni calificaciones.
    La firma y las referencias completas las agrega Python; la IA solo escribe la cita en texto.
    """
    def build(self) -> str:
        sys_prompt = self.get_system_prompt()

        instrucciones_act = ""
        if self.pb.actividad and getattr(self.pb.actividad, "instrucciones", ""):
            instrucciones_act = str(self.pb.actividad.instrucciones).strip()[:700]
        bloque_instrucciones = ""
        if instrucciones_act:
            bloque_instrucciones = f"- Instrucciones de la actividad (úsalas SOLO para saber qué tipo de documento se solicitó; NO las menciones): {instrucciones_act}\n"

        estructura_reflexion = (
            "El párrafo de reflexión debe tener tres partes con tus propias palabras: "
            "(1) una oración introductoria cálida que invite a reflexionar (por ejemplo: 'Te invito a que dediques un momento a pensar en lo siguiente:'); "
            "(2) UNA pregunta de reflexión metacognitiva, amable y neutra; "
            "(3) una oración final breve que explique por qué detenerse a reflexionar así ayuda a consolidar lo aprendido (sin consejos de contenido ni cifras). "
            "PROHIBIDO dejar la pregunta aislada, sin introducción ni cierre."
        )

        if self.pb.observaciones and self.pb.observaciones_textuales:
            linea_estado = "- Observaciones TEXTUALES del asesor (se pegan sin alterar en el párrafo de área de oportunidad).\n"
            inst_fortaleza = (
                "Inicia con 'Como fortaleza,' y en UNA o DOS oraciones reconoce únicamente que el estudiante entregó su trabajo en el tipo de documento solicitado. "
                "NO afirmes que cumplió con todo lo solicitado y NO elogies procedimientos, cálculos, orden ni habilidades."
            )
            inst_oportunidad = (
                "¡REGLA ESTRICTA!: Escribe EXACTAMENTE esta frase introductoria:\n"
                "'Como área de oportunidad, te comparto lo siguiente:'\n"
                f"Y justo debajo, pega EXACTAMENTE SIN ALTERAR el siguiente texto:\n{self.pb.observaciones}\n"
                "Después, en un párrafo nuevo e independiente, escribe la reflexión (la pregunta, por ejemplo, sobre cómo comprobaría su resultado o qué paso revisaría primero), "
                "derivada ÚNICAMENTE del texto pegado. NO repitas ni parafrasees el texto pegado. "
                f"{estructura_reflexion}"
            )
        elif self.pb.observaciones:
            linea_estado = f"- Datos del trabajo del estudiante (Única fuente de datos específicos; NO digas que son 'observaciones' ni hables de un asesor en tercera persona): {self.pb.observaciones}\n"
            inst_fortaleza = (
                "Inicia con 'Como fortaleza,' y en UNA o DOS oraciones reconoce que el estudiante entregó su trabajo en el tipo de documento solicitado. "
                "Si los datos del trabajo mencionan aciertos concretos (datos, ecuaciones o resultados correctos), cítalos TAL CUAL aparecen. "
                "NO afirmes que cumplió con todo lo solicitado y NO elogies procedimientos, cálculos, orden ni habilidades que no estén en esos datos."
            )
            inst_oportunidad = (
                "Inicia con 'Como área de oportunidad,' y describe de forma clara, precisa y asertiva lo señalado en los datos del trabajo, "
                "citando TAL CUAL los datos, resultados o ecuaciones que ahí aparezcan (sin recalcular ni corregir; escribe las ecuaciones en texto plano, por ejemplo 3x + 5 = 20, nunca en LaTeX) "
                "y sin suavizar ni cambiar su sentido. No des consejos ni indicaciones de cómo mejorar. "
                "Después, en un párrafo nuevo e independiente, escribe la reflexión, vinculada con lo señalado "
                "(por ejemplo, la pregunta: ¿Cómo podrías comprobar que el resultado de este paso es correcto?). "
                f"{estructura_reflexion} "
                "TIENES TERMINANTEMENTE PROHIBIDO repetir en otro lugar lo ya integrado."
            )
        else:
            linea_estado = "- Estado de la entrega: cumple con todo lo solicitado.\n"
            inst_fortaleza = (
                "Inicia con 'Como fortaleza,' y en DOS oraciones: la primera reconoce que el estudiante entregó su trabajo en el tipo de documento solicitado y que cumplió con todo lo solicitado en la actividad; "
                "la segunda señala que eso refleja que atendió las indicaciones y que su entrega está completa. "
                "NO agregues elogios sobre procedimientos, cálculos, resultados, orden, claridad ni habilidades: en este módulo los resultados son correctos o incorrectos y no hay otro margen que valorar."
            )
            inst_oportunidad = (
                "En este caso la carta NO lleva un área de oportunidad con contenido: PROHIBIDO escribir la frase 'Como área de oportunidad', inventar pendientes o aludir a 'observaciones' o a la revisión de un asesor. "
                "En su lugar, escribe un párrafo de reflexión con estas partes, con tus propias palabras: "
                "(1) una oración de transición natural que diga que en esta actividad no se detectaron áreas de oportunidad y que, aun así, siempre es importante hacernos preguntas que nos lleven a reflexionar sobre lo que hacemos, en este caso su actividad integradora "
                "(por ejemplo: 'Si bien no se detectaron áreas de oportunidad en tu actividad, siempre es valioso hacernos preguntas que nos inviten a reflexionar sobre lo que hacemos; por ello, te planteo la siguiente:'); "
                "(2) UNA pregunta de reflexión metacognitiva, amable y neutra, general, para consolidar lo aprendido "
                "(por ejemplo: ¿Qué parte del proceso de resolución te pareció más interesante y cómo podrías trasladar esta experiencia a otros problemas de tu entorno diario?). Sin cifras ni temas ajenos. "
                "Puedes cerrar con una oración final muy breve (opcional). PROHIBIDO dejar la pregunta aislada, sin la oración de transición."
            )

        # Recursos (omitir la categoría interna si es "Otro") y cita en texto tomada de los datos de referencia
        rec_items = []
        hay_citas = False
        if self.pb.actividad and self.pb.actividad.recursos:
            for r in self.pb.actividad.recursos:
                tipo_limpio = (r.tipo or "").strip()
                cita = _cita_en_texto(r.url)
                if tipo_limpio and tipo_limpio.lower() != "otro":
                    linea = f"- URL: {r.url} (Tipo: {tipo_limpio}. Propósito: {r.descripcion})"
                else:
                    linea = f"- URL: {r.url} (Propósito: {r.descripcion})"
                if cita:
                    hay_citas = True
                    linea += f" | CITA EN TEXTO OBLIGATORIA: {cita}"
                rec_items.append(linea + "\n")
        rec_str = "".join(rec_items)

        bloque_recursos = ""
        if rec_str:
            regla_citas = ""
            if hay_citas:
                regla_citas = (
                    "Cuando un recurso traiga 'CITA EN TEXTO OBLIGATORIA', copia esa cita EXACTAMENTE como aparece (con paréntesis, autor y año) justo después de mencionar el recurso y antes de la URL. "
                    "NO escribas la lista de referencias ni la palabra 'Referencias': el sistema la agrega automáticamente al final. "
                )
            bloque_recursos = (
                "\n6. **RECURSOS EDUCATIVOS DIGITALES:**\n"
                "¡REGLA OBLIGATORIA DE SEPARACIÓN!: Redacta CADA RECURSO en su PROPIO PÁRRAFO INDEPENDIENTE, separado del siguiente por un doble salto de línea (un renglón en blanco). "
                "ESTÁ ESTRICTAMENTE PROHIBIDO juntar dos o más recursos en un mismo párrafo. "
                "Explica en tono cordial para qué sirve el recurso según su propósito (como material para reforzar lo visto) y comparte la URL completa tal como aparece, escrita como texto simple (NUNCA en formato Markdown con corchetes y paréntesis). "
                f"{regla_citas}"
                "PROHIBIDO usar la palabra 'Recursos' como título, usar viñetas o escribir frases robóticas como 'recurso de tipo otro'. Intégralos de forma natural en prosa fluida.\n"
                f"Recursos a incluir:\n{rec_str}"
            )

        if self.pb.actividad and self.pb.actividad.frase:
            texto_frase = self.pb.actividad.frase.texto
            autor_frase = self.pb.actividad.frase.autor
        else:
            texto_frase = "Siempre parece imposible hasta que se hace"
            autor_frase = "Nelson Mandela"

        # Apertura controlada: distinguir entre Proyecto Integrador (módulo) y Actividad Integradora (semana)
        es_proyecto = "proyecto integrador" in self.n_act.lower()
        if es_proyecto:
            recordatorio_objetivo = "- Recuerda de forma natural que el propósito de este proyecto es poner en práctica e integrar lo aprendido durante el módulo (PROHIBIDO decir 'en la semana').\n"
        else:
            recordatorio_objetivo = "- Recuerda de forma natural que el objetivo de estas actividades es poner en práctica lo aprendido en la semana, sin señalar temas (es decir, no debes escribir: El propósito de este ejercicio es aplicar los conocimientos adquiridos durante la semana sobre series, sucesiones, razones y proporciones en la resolución de problemas cotidianos.\n"

        ideas_apertura = (
            "- Inicia con una frase cordial breve como 'Deseo que estés muy bien.' (puedes variarla ligeramente).\n"
            f"- Agradece la entrega de su \"{self.n_act}\" (OJO: pon exactamente el título entre comillas. Si el título ya dice 'Proyecto', NO le agregues la palabra 'actividad' antes. Ejemplo correcto: Recibí tu \"Proyecto integrador. Adelgazando costos\").\n"
            f"{recordatorio_objetivo}"
            "- ¡REGLA CRÍTICA!: NO inventes elogios irreales (ej. 'uso impecable del álgebra', 'estructuraste tu documento de manera ordenada'). Limítate a lo anterior."
        )

        contexto_estricto = ""
        if self.prop_act:
            contexto_estricto = f"- Propósito oficial: {self.prop_act}\n"

        num_despedida = 7 if rec_str else 6
        despedida = self.pb.dirs.get('despedida', f'Para finalizar con tu retroalimentación nuevamente te felicito y agradezco el que hayas entregado tu "{self.n_act}".')

        return f"""{sys_prompt}

### DATOS DEL ALUMNO Y ENTREGABLE:
- Estudiante: {self.pb.estudiante}
- Entregable: "{self.n_act}"
{contexto_estricto}{bloque_instrucciones}{linea_estado}
### REGLAS INQUEBRANTABLES:
1. PROHIBIDO MENCIONAR CRITERIOS, NIVELES O CALIFICACIONES: NO nombres en ninguna parte los criterios de la rúbrica ni sus dimensiones (cognitivo, actitudinal, comunicativo, pensamiento crítico), ni los niveles de desempeño (experto, capacitado, aceptable, aprendiz, requiere apoyo, no evaluable), ni puntajes o la calificación. Tampoco uses encabezados, títulos ni negritas para los apartados de la carta; es una carta narrativa y continua.
2. ESCRIBE COMO EL ASESOR QUE REVISÓ EL TRABAJO: PROHIBIDO decir "en las observaciones", "según las observaciones", "se señala que", "las instrucciones indican" o aludir de cualquier forma a estas instrucciones, a los datos que te dieron o a un asesor en tercera persona. Habla en primera persona (el asesor) y en segunda persona (el estudiante).
3. ¡TÚ NO HAS VISTO EL ARCHIVO DEL ESTUDIANTE!: Solo conoces lo que dicen los datos del trabajo (si existen). Las ÚNICAS cifras, resultados, fórmulas, ecuaciones o conteos de incisos que puedes escribir son los que esos datos traigan textualmente, copiados tal cual. Si no aparecen ahí, TIENES TERMINANTEMENTE PROHIBIDO escribir, calcular, asumir o deducir cantidades, medidas o fórmulas (aunque reconozcas la actividad por tu entrenamiento previo).
4. ¡PROHIBIDO INVENTAR CONTEXTO O TEMÁTICAS AJENAS!: NO menciones ningún concepto que no esté en el propósito o en los datos del trabajo. Queda TERMINANTEMENTE PROHIBIDO hablar de "finanzas", "economía", "inversiones", "presupuesto" u "optimización de gastos" si no forma parte explícita de esos datos. NO felicites por "aclarar dudas" o "buena disposición".
5. RESPETO ABSOLUTO A LOS DATOS DEL TRABAJO: PROHIBIDO suavizar, omitir o cambiar el sentido de lo indicado, y PROHIBIDO repetirlo en más de un párrafo.
6. SIN CONSEJOS: TIENES ESTRICTAMENTE PROHIBIDO dar sugerencias o indicaciones de cómo mejorar el contenido del trabajo. La única invitación permitida es la genérica sobre redacción del párrafo 5.
7. {self.pb.dirs.get('reglas_formato', '')}

### ESTRUCTURA OBLIGATORIA (CARTA NARRATIVA, SEPARA CADA PÁRRAFO CON DOBLE SALTO DE LÍNEA):

1. **SALUDO PERSONALIZADO:**
   Inicia EXACTAMENTE con: **Apreciable, {self.pb.estudiante}.** (Doble salto de línea después).

2. **INTRODUCCIÓN:**
   Redacta la apertura con tus propias palabras basándote en estas reglas:
   {ideas_apertura}

3. **FORTALEZA:**
   {inst_fortaleza}

4. **ÁREA DE OPORTUNIDAD Y REFLEXIÓN:**
   {inst_oportunidad}

5. **INVITACIÓN A ESCRIBIR BIEN (PROHIBIDO CUALQUIER OTRA SUGERENCIA):**
   En un párrafo breve y genérico, recuerda que la escritura es parte de nuestro día a día y que es importante revisar siempre la redacción, la ortografía, la gramática y la sintaxis antes de enviar las entregas, para que el texto sea coherente y fácil de leer.{bloque_recursos}

{num_despedida}. **DESPEDIDA Y FIRMA:**
   Copia esto tal cual, deteniéndote en la firma:

{despedida}

Me despido con esta frase de {autor_frase}: **"{texto_frase}"**.

Recuerda que siempre estoy para ti al otro lado de la pantalla. Me puedes contactar por medio de los canales institucionales.

{self.firma_corta}"""


class _FormatErrorPrompt(_BasePrompt):
    """Prompt exclusivo para cuando el alumno entrega un formato incorrecto (ej. Word en lugar de PPT)."""
    def build(self) -> str:
        sys_prompt = self.get_system_prompt()
        
        # Recuperamos la observación textual del error (Ej. "Entregaste un .docx en lugar de un .pptx")
        obs_contexto = self.pb.observaciones if self.pb.observaciones else "entregaste un documento en un formato distinto al solicitado en las instrucciones."
        
        return f"""{sys_prompt}

### DATOS DEL ALUMNO Y ACTIVIDAD:
- Estudiante: {self.pb.estudiante}
- Actividad: "{self.n_act}"
- DETALLE DEL ERROR DE FORMATO: {obs_contexto}

### INSTRUCCIÓN CRÍTICA DE FORMATO INCORRECTO:
Redacta un mensaje breve y directo (máximo 2 párrafos) con empatía pero firmeza en español de México.
DEBES mencionar explícitamente qué formato entregó y qué formato debía entregar basándote en el "DETALLE DEL ERROR DE FORMATO" proporcionado arriba.

¡REGLAS DE ORO INQUEBRANTABLES!:
1. TIENES ESTRICTAMENTE PROHIBIDO decir "revisé con detenimiento", "leí tu trabajo" o "analicé tu entrega". Al tener un formato incorrecto NO se revisó el contenido, solo se recibió el archivo. 
2. TIENES ESTRICTAMENTE PROHIBIDO invitar al alumno a "corregir", "reingresar" o "volver a entregar" la actividad actual. El reglamento NO permite segundas entregas si ya tiene la calificación mínima aprobatoria (60 puntos). Solo invítalo a leer con calma las instrucciones para "futuras entregas" o "próximas actividades".
3. TIENES ESTRICTAMENTE PROHIBIDO desglosar los criterios de la rúbrica (Cognitivo, etc.). NO los menciones para nada.

Ejemplo del tono y estilo que debes usar:
"Recibí tu trabajo de la "{self.n_act}", sin embargo, {obs_contexto}. Por esta razón, la actividad queda con calificación mínima, ya que el formato solicitado es parte esencial de la entrega. Te invito con cariño a leer con calma las instrucciones antes de subir tus trabajos; este pequeño paso te ayudará a evitar contratiempos en tus futuras entregas."

### ESTRUCTURA OBLIGATORIA:
1. **SALUDO:** Inicia EXACTAMENTE con: **Apreciable, {self.pb.estudiante}.** (Dando un doble salto de línea después).
2. **CUERPO DEL MENSAJE:** Redacta la observación del error de formato. 
3. **DESPEDIDA:** Usa exactamente esta firma corta:
{self.firma_corta}"""


class _PlagiarismPrompt(_BasePrompt):
    """Prompt exclusivo para casos de Plagio."""
    def build(self) -> str:
        sys_prompt = self.get_system_prompt()
        obs_contexto = self.pb.observaciones if self.pb.observaciones else "Se detectó plagio total en el entregable."
        instruccion_plagio = self.pb.dirs.get("plagio_total", "El entregable se sitúa como no evaluable en todos los criterios debido a que se detectó plagio total.")
        
        return f"""{sys_prompt}

### DATOS DEL ALUMNO Y ENTREGABLE:
- Estudiante: {self.pb.estudiante}
- Entregable: "{self.n_act}"
- Motivo y detalle específico del plagio (proporcionado por el asesor): {obs_contexto}

### INSTRUCCIÓN PARA PLAGIO TOTAL:
{instruccion_plagio}

### REGLAS OBLIGATORIAS:
- Indica claramente que todos los criterios se registran como no evaluables debido a que se detectó plagio.
- DEBES integrar de manera firme, directa y explícita el "Motivo y detalle específico del plagio" proporcionado arriba por el asesor (por ejemplo, cuando la información o los datos plasmados no corresponden con los de la plataforma para su generación porque fueron copiados de internet). NO omitas ni suavices esta explicación.
- Redacta un mensaje corto y directo (1 a 2 párrafos).
- NO describas ni desgloses los criterios de la rúbrica.
- NO incluyas recomendaciones ni recursos educativos.
- NO incluyas frases motivacionales o despedidas extensas.

Comienza EXACTAMENTE con:
**Apreciable, {self.pb.estudiante}.**

Firma:
{self.firma_corta}"""


class _ForumPrompt(_BasePrompt):
    """Prompt exclusivo para Foros de Integración con estructura exacta."""
    def build(self) -> str:
        sys_prompt = self.get_system_prompt()
        crit_str = self.get_criterios_formateados()

        if self.pb.observaciones and self.pb.observaciones_textuales:
            inst_obs = f"Pega EXACTAMENTE Y SIN ALTERAR el siguiente texto proporcionado por el asesor:\n{self.pb.observaciones}"
        elif self.pb.observaciones:
            inst_obs = f"Desarrolla con empatía y firmeza pedagógica las áreas de mejora basadas ESTRICTAMENTE en esta nota del asesor: {self.pb.observaciones}."
        else:
            inst_obs = "(El estudiante no tiene observaciones específicas. Pasa directamente al siguiente párrafo sin mencionar fallas)."

        return f"""{sys_prompt}

### DATOS DEL ALUMNO Y FORO:
- Estudiante: {self.pb.estudiante}
- Espacio evaluado: {self.n_act}
- Evaluaciones (EN ORDEN ESTRICTO: Cognitivo, Actitudinal, Comunicativo, Colaborativo, Pensamiento crítico):
{crit_str}
- Notas específicas del Asesor: {self.pb.observaciones if self.pb.observaciones else "Todo correcto según los niveles."}

### REGLAS DE ORO DE FORMATO PARA EL FORO (¡MUY IMPORTANTE!):
- {self.pb.dirs.get('reglas_formato', 'ESTÁ ESTRICTAMENTE PROHIBIDO usar subtítulos Markdown.')}
- ESTÁ ESTRICTAMENTE PROHIBIDO usar negritas para títulos o viñetas (NO escribas "Criterio cognitivo", "Criterio actitudinal", etc.).
- ESTÁ ESTRICTAMENTE PROHIBIDO mencionar el nombre de los niveles obtenidos (NO escribas las palabras "experto", "capacitado", "aceptable", "aprendiz", etc.). Tu trabajo es interpretar el nivel y describirlo de manera totalmente cualitativa en formato de carta.
- ESTÁ ESTRICTAMENTE PROHIBIDO inventar temáticas ajenas, cifras específicas o dar recomendaciones sobre "finanzas", "economía", "presupuestos" o "matemáticas" en la despedida.

### ESTRUCTURA ESTRICTA DE PÁRRAFOS INDEPENDIENTES:
DEBES SEPARAR TUS IDEAS EXACTAMENTE EN LOS SIGUIENTES 6 PÁRRAFOS CORTOS. (Da un doble salto de línea entre cada párrafo y PROHIBIDO ponerles título):

1. **SALUDO:** Inicia exactamente con: **Apreciable, {self.pb.estudiante}.** (En su propio renglón).

2. **PÁRRAFO 1 (Apertura):** Agradece su participación en el foro y menciona de forma natural que este espacio brinda la oportunidad de intercambiar ideas y consolidar conocimientos.

3. **PÁRRAFO 2 (Aciertos / Esfuerzo):** Reconoce su esfuerzo detallando cualitativamente sus intervenciones (Cognitivo, Actitudinal). Menciona que sus aportaciones enriquecen el diálogo y fortalecen el aprendizaje.

4. **PÁRRAFO 3 (Observaciones Específicas):** 
   {inst_obs}

5. **PÁRRAFO 4 (Recomendación Obligatoria):** Sugiere poner especial atención a la ortografía y gramática en sus participaciones, indicando que el cuidado en la redacción refleja esmero académico. (PROHIBIDO dar sugerencias financieras aquí).

6. **PÁRRAFO 5 (Valor del foro y Convivencia):** Recuerda de forma fluida que estos espacios reúnen a personas con pensamientos diversos, por lo que el respeto y la tolerancia son fundamentales, y que esta interacción invita a mantener una actitud abierta.

7. **CIERRE EXACTO Y DESPEDIDA:**
   Finaliza copiando EXACTAMENTE esta oración sin cambiar ni una palabra (será el final de tu mensaje, no agregues el nombre del asesor):

Confío en que todo lo aprendido durante estas cuatro semanas te sea de gran utilidad en tu formación.

{self.firma_corta}
"""
