"""Génère les transcriptions de référence de l'évaluateur (evals/evaluador/*.json).

Les transcriptions sont écrites ici, à la main, sous forme de listes de répliques ; le script
calcule ce qui serait pénible et fragile à écrire dans le JSON :
- `turnIndex` et `id` de chaque erreur (indice de la première réplique de l'élève, à partir
  d'une réplique donnée, qui contient le fragment `original`) ;
- des horodatages plausibles (`start`, `end`) et une confiance Whisper (`confianza`) par
  réplique, selon le profil de l'élève (débit, temps de réaction, hésitations « ... »).

Lancer depuis la racine du dépôt : python evals/evaluador/build_dataset.py
Les notes de référence (`notas_referencia`) sont un jugement de professeur, fixé à la main.
"""

import json
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
TOLERANCE = 2.0
TEACHER_WPM = 150

# Profils de débit : mots par minute, temps de réaction avant de répondre, temps de réaction
# quand la réplique contient une hésitation (« ... »), confiance moyenne de Whisper.
PROFILES = {
    "a2_debil": {"wpm": 58, "gap": 1.8, "long_gap": 4.2, "conf": 0.66},
    "a2_plus": {"wpm": 75, "gap": 1.4, "long_gap": 3.4, "conf": 0.79},
    "b1": {"wpm": 88, "gap": 1.2, "long_gap": 2.5, "conf": 0.82},
    "b1_plus": {"wpm": 100, "gap": 1.0, "long_gap": 2.0, "conf": 0.86},
    "b2": {"wpm": 118, "gap": 0.8, "long_gap": 1.6, "conf": 0.9},
    "placement": {"wpm": 86, "gap": 1.3, "long_gap": 3.6, "conf": 0.81},
}


def T(text: str, section: str | None = None) -> tuple:  # noqa: N802 — lisibilité des listes
    return ("teacher", text, section)


def U(text: str, section: str | None = None) -> tuple:  # noqa: N802
    return ("user", text, section)


def E(original, correction, category, severity, explanation, after=0):  # noqa: N802
    return {
        "original": original,
        "correction": correction,
        "category": category,
        "severity": severity,
        "explanationFr": explanation,
        "after": after,
    }


# ---------------------------------------------------------------------------
# 1. A2 faible
# ---------------------------------------------------------------------------

A2_DEBIL = {
    "tipo_sesion": "conversacion",
    "nivel_objetivo": "A2.1",
    "nivel_actual": "A2.1",
    "historial": [],
    "mision": None,
    "lines": [
        T("¡Hola, Cantin! ¿Cómo estás hoy?"),
        U("Hola... estoy bien, gracias. Un poco cansado."),
        T("Ah, ¿por qué estás cansado?"),
        U("Porque... eh... yo trabajo mucho esta semana. Yo soy fatigué... ¿cómo se dice fatigué?"),
        T("Se dice «cansado». Estás cansado. ¿Y qué haces el fin de semana para descansar?"),
        U("El fin de semana... yo voy a la parc con mi hija. Ella tiene cinco años. "
          "Ella gusta mucho los animales."),
        T("¡Qué lindo! ¿Y qué animales le gustan a tu hija?"),
        U("Le gusta... los perros y los... chats... gatos. Nosotros no tenemos perro porque "
          "el departamento es petit."),
        T("Entiendo, un departamento pequeño. ¿Y el sábado pasado, qué hicieron?"),
        U("El sábado pasado... nosotros vamos a la casa de mi madre. Comemos un pastel. Fue bien."),
        T("¿Ah, sí? ¿Dónde vive tu mamá?"),
        U("¿Perdón? No entiendo."),
        T("Tu mamá, ¿en qué ciudad vive?"),
        U("Ah, ella vive en Lyon. Es una ciudad grande, en Francia. Hay mucho... comment on "
          "dit... restaurantes."),
        T("¡Qué bien! ¿Y a ti te gusta cocinar?"),
        U("Sí, me gusta cocinar pero no soy muy bueno. Yo cocino la pasta y el arroz. Es fácil."),
        T("La pasta es fácil, sí. ¿Qué vas a hacer este fin de semana?"),
        U("Este fin de semana... yo voy a... ir al cine con mi esposa. Queremos ver una "
          "película de... acción."),
        T("¡Qué padre! Bueno, ya casi terminamos. ¿Quieres preguntarme algo?"),
        U("Eh... sí. ¿Tú tienes hijos?"),
        T("No, no tengo hijos, pero tengo un gato. Se llama Pancho."),
        U("Jaja, es un bonito nombre. Bueno, gracias, hasta luego."),
    ],
    "errors": [
        E("Yo soy fatigué", "Estoy cansado", "ser_estar", 2,
          "Un état passager (la fatigue) se dit avec « estar »."),
        E("fatigué", "cansado", "uso_frances", 2, "Mot français : « cansado »."),
        E("a la parc", "al parque", "galicismo", 2,
          "« parque » est masculin et a + el = « al »."),
        E("Ella gusta mucho los animales", "A ella le gustan mucho los animales", "gustar", 2,
          "Avec « gustar », la personne est complément : « le gustan »."),
        E("Le gusta... los perros", "Le gustan los perros", "gustar", 2,
          "« gustar » s'accorde avec ce qui plaît : « los perros » → « gustan »."),
        E("es petit", "es pequeño", "uso_frances", 2, "Mot français : « pequeño »."),
        E("nosotros vamos a la casa", "fuimos a la casa", "conjugacion", 2,
          "Action passée et terminée : prétérit « fuimos »."),
        E("Comemos un pastel", "Comimos un pastel", "conjugacion", 2,
          "Au passé : « comimos »."),
        E("Fue bien", "Estuvo muy bien / La pasamos bien", "lexico_impreciso", 1,
          "Pour dire qu'un moment s'est bien passé : « estuvo bien » ou « la pasamos bien »."),
    ],
    "notas_referencia": {
        "listening": 10, "fluency": 8, "grammar": 8, "vocabulary": 8.5,
        "pronunciation": 10, "interaction": 10,
    },
}

# ---------------------------------------------------------------------------
# 2. A2+
# ---------------------------------------------------------------------------

A2_PLUS = {
    "tipo_sesion": "conversacion",
    "nivel_objetivo": "A2.2",
    "nivel_actual": "A2.2",
    "historial": [],
    "mision": None,
    "lines": [
        T("¡Hola! ¿Qué tal tu semana?"),
        U("Hola, Profe. Mi semana fue bastante tranquila. Trabajé mucho, pero el jueves salí "
          "con unos amigos a un bar nuevo en el centro."),
        T("¡Qué bien! ¿Y qué tal el bar?"),
        U("Era muy bonito, con música en vivo. Tomamos cerveza y hablamos mucho. Pero era un "
          "poco caro para mí."),
        T("Ah, ¿sí? ¿Cuánto costaba una cerveza?"),
        U("Costaba ocho euros, es mucho. En Francia los bares son caros. ¿En México es más "
          "barato?"),
        T("Sí, en general es más barato. Oye, me contaste que te gusta viajar. ¿Cuál fue tu "
          "último viaje?"),
        U("Mi último viaje fue en España, en Barcelona, el verano pasado. Fui con mi novia por "
          "una semana."),
        T("¿Y qué hicieron allá?"),
        U("Visitamos muchos monumentos, por ejemplo la Sagrada Familia. Hacía mucho calor, "
          "entonces íbamos a la playa cada tarde. Un día, mi novia perdía su teléfono en la "
          "playa."),
        T("¡No! ¿Y lo encontraron?"),
        U("Sí, por suerte. Un señor lo encontró y lo dio a la policía. Estábamos muy contentos."),
        T("¡Qué suerte! ¿Y qué te pareció la comida?"),
        U("La comida era deliciosa. Comí paella y tapas. Pero yo prefiero la comida mexicana, "
          "me encanta los tacos."),
        T("¡Eso me gusta escuchar! ¿Has probado los tacos al pastor?"),
        U("No, nunca he probado. ¿Qué es exactamente?"),
        T("Son tacos de cerdo marinado, con piña. Son típicos de la Ciudad de México."),
        U("Ah, suena muy rico. Quiero ir a México por probar la comida auténtica. Tal vez el "
          "próximo año."),
        T("¡Ojalá! ¿Y qué ciudades te gustaría visitar?"),
        U("Me gustaría visitar Oaxaca porque mi amiga dice que es muy bonita y la gente es muy "
          "amable. También la Ciudad de México, claro."),
        T("Muy buena elección. Bueno, se nos acabó el tiempo. ¡Muy bien hoy!"),
        U("Gracias, Profe, hasta la próxima."),
    ],
    "errors": [
        E("fue en España", "fue a España", "preposiciones", 1,
          "Avec un déplacement : « ir a », donc « mi viaje fue a España »."),
        E("perdía su teléfono", "perdió su teléfono", "preterito_imperfecto", 2,
          "Action ponctuelle dans le récit : prétérit « perdió »."),
        E("lo dio a la policía", "se lo dio a la policía", "pronombres", 1,
          "« le » devient « se » devant « lo » : « se lo dio »."),
        E("me encanta los tacos", "me encantan los tacos", "gustar", 2,
          "« encantar » s'accorde avec « los tacos »."),
        E("nunca he probado", "nunca los he probado", "pronombres", 1,
          "Il faut reprendre l'objet : « nunca los he probado »."),
        E("por probar", "para probar", "por_para", 2, "But : « para + infinitif »."),
    ],
    "notas_referencia": {
        "listening": 13, "fluency": 12, "grammar": 11.5, "vocabulary": 12,
        "pronunciation": 12, "interaction": 13,
    },
}

# ---------------------------------------------------------------------------
# 3. B1
# ---------------------------------------------------------------------------

B1 = {
    "tipo_sesion": "conversacion",
    "nivel_objetivo": "B1.1",
    "nivel_actual": "B1.1",
    "historial": [
        {"listening": 12, "fluency": 11.5, "grammar": 10.5, "vocabulary": 12,
         "pronunciation": 12, "interaction": 12.5},
        {"listening": 12.5, "fluency": 12, "grammar": 11, "vocabulary": 12,
         "pronunciation": 12, "interaction": 13},
    ],
    "mision": "Usar el subjuntivo al menos dos veces",
    "lines": [
        T("¡Hola, Cantin! ¿Cómo te fue en el trabajo esta semana?"),
        U("Hola. Pues, la verdad, fue una semana bastante complicada. Tuvimos un proyecto muy "
          "importante y tenía que quedarme en la oficina hasta las nueve de la noche casi "
          "todos los días."),
        T("Uf, qué cansado. ¿Y de qué se trata el proyecto?"),
        U("Es una nueva aplicación para un cliente, una empresa de seguros. Yo soy responsable "
          "de la parte de los datos. Es interesante, pero el cliente cambia de opinión todo el "
          "tiempo y es muy molesto."),
        T("Me imagino. ¿Trabajas a veces desde casa?"),
        U("Sí, dos días por semana. Antes de la pandemia, nunca trabajaba desde casa, pero "
          "ahora es normal. Me gusta porque no pierdo tiempo en el transporte."),
        T("¿Y crees que es mejor trabajar desde casa o en la oficina?"),
        U("Depende. Para mí, en casa soy más productivo porque hay menos ruido. Pero creo que "
          "es importante que vemos a los colegas, porque si no, la comunicación es más "
          "difícil."),
        T("Tienes razón. ¿Hubo algún problema de comunicación en tu equipo?"),
        U("Sí, el mes pasado hubo un malentendido. Un colega estaba enviando un correo al "
          "cliente con informaciones falsas, porque no hemos hablado antes. Fue un poco "
          "embarazoso para todos."),
        T("¡Uy! ¿Y cómo lo resolvieron?"),
        U("Mi jefe llamó al cliente para explicar la situación. Al final, el cliente estuvo "
          "comprensivo. Después de eso, decidimos hacer una reunión corta cada mañana."),
        T("Muy buena idea. ¿Y qué te gustaría cambiar en tu trabajo si pudieras?"),
        U("Si pudiera, me gustaría tener más tiempo para aprender cosas nuevas, por ejemplo la "
          "inteligencia artificial. También quiero que mi empresa me deja trabajar tres días "
          "en casa."),
        T("¿Y has hablado con tu jefe de eso?"),
        U("Todavía no. Espero el buen momento. Él está muy estresado en este momento con el "
          "proyecto."),
        T("Tiene sentido esperar. Oye, ¿y qué haces para relajarte después de un día tan largo?"),
        U("Normalmente hago deporte, corro en el parque cerca de mi casa. O miro una serie en "
          "la tele. Ahorita estoy viendo una serie colombiana muy buena, sobre una familia de "
          "cafeteros."),
        T("¡Qué chévere! ¿Cómo se llama?"),
        U("No me acuerdo del nombre exacto... pero te lo puedo mandar después. ¿Tú ves series?"),
        T("A veces, sí. Me gustan las series policiacas. Bueno, ¡ya es hora! Hablaste muy bien "
          "hoy."),
        U("Gracias, Profe. Nos vemos el jueves."),
    ],
    "errors": [
        E("es importante que vemos", "es importante que veamos", "subjuntivo", 2,
          "Après « es importante que » : subjonctif."),
        E("estaba enviando un correo", "envió un correo", "preterito_imperfecto", 2,
          "Action terminée dans le récit : prétérit « envió »."),
        E("informaciones", "información", "galicismo", 1,
          "« información » s'emploie au singulier (« des informations » = « información »)."),
        E("no hemos hablado antes", "no habíamos hablado antes", "conjugacion", 2,
          "Antériorité dans le passé : plus-que-parfait « habíamos hablado »."),
        E("estuvo comprensivo", "fue comprensivo", "ser_estar", 1,
          "Pour une attitude de la personne, on préfère « ser »."),
        E("me deja trabajar", "me deje trabajar", "subjuntivo", 2,
          "Après « quiero que » : subjonctif « deje »."),
        E("Espero el buen momento", "Espero el momento adecuado", "galicismo", 1,
          "Calque de « le bon moment » : « el momento adecuado »."),
    ],
    "notas_referencia": {
        "listening": 13, "fluency": 12.5, "grammar": 11, "vocabulary": 12.5,
        "pronunciation": 12, "interaction": 13,
    },
}

# ---------------------------------------------------------------------------
# 4. B1+ avec des formes d'Espagne (variante_espana : pas de pénalité)
# ---------------------------------------------------------------------------

B1_PLUS = {
    "tipo_sesion": "conversacion",
    "nivel_objetivo": "B1.2",
    "nivel_actual": "B1.2",
    "historial": [],
    "mision": None,
    "lines": [
        T("¡Hola! ¿Qué tal tu fin de semana?"),
        U("¡Hola! Pues muy bien, gracias. El sábado cogí el coche y fui a la montaña con unos "
          "amigos. Hicimos una ruta de senderismo de quince kilómetros."),
        T("¡Quince kilómetros! ¿Y cómo estuvo?"),
        U("Fue increíble, aunque al final estábamos agotados. El paisaje era precioso, con "
          "lagos y bosques. Lo malo es que se me olvidó el móvil en casa, así que no pude "
          "sacar fotos."),
        T("¡Qué lástima! ¿Y tus amigos no tomaron fotos?"),
        U("Sí, sí, ellos sacaron muchas. Me las van a mandar por correo. Bueno, ¿y vosotros, "
          "en México, hacéis mucho senderismo?"),
        T("Sí, mucha gente va a caminar al Nevado de Toluca o al Ajusco. Oye, ¿y hoy qué "
          "hiciste?"),
        U("Hoy he ido a la oficina por la mañana y he tenido tres reuniones seguidas. Después "
          "he comido con un compañero en un restaurante japonés."),
        T("¿Y qué tal la comida japonesa?"),
        U("Estaba buenísima. Yo pedí un ramen y él un plato de sushi. Lo que más me gusta es "
          "que siempre hay mucha gente, entonces sabes que la comida es fresca."),
        T("¿Y si tuvieras que elegir una sola cocina para el resto de tu vida?"),
        U("¡Qué pregunta tan difícil! Creo que elegiría la cocina mexicana, porque es muy "
          "variada. Pero si pudiera, añadiría el queso francés, claro, no podría vivir sin "
          "queso."),
        T("¡Típico de un francés! ¿Y cocinas tú?"),
        U("Sí, me encanta cocinar. Ayer preparé unas enchiladas verdes por primera vez. Fue un "
          "poco difícil hacer la salsa, porque no encontraba los tomatillos en el supermercado "
          "y tuve que ir en una tienda especializada."),
        T("¡Qué bien que encontraste tomatillos! ¿Y te quedaron ricas?"),
        U("Sí, bastante. Mis amigos dijeron que estaban muy ricas, pero creo que eran demasiado "
          "picantes para ellos. La próxima vez pondré menos chile."),
        T("Jaja, buena idea. ¿Y qué planes tienes para las vacaciones de diciembre?"),
        U("Todavía no estoy seguro. Mi novia quiere que vamos a Colombia, pero yo prefiero "
          "quedarme en Francia con mi familia para Navidad. Vale, ya veremos."),
        T("Colombia en diciembre es muy lindo, hay mucha fiesta. ¿Ya conoces Colombia?"),
        U("No, nunca he estado allí. Me dijeron que Cartagena es preciosa y que la gente es "
          "muy simpática. Si al final vamos, os mandaré fotos... bueno, te mandaré fotos a ti."),
        T("¡Claro que sí! Bueno, ¡excelente conversación!"),
        U("Gracias, ha sido un placer. ¡Hasta la próxima!"),
    ],
    "errors": [
        E("cogí el coche", "tomé el carro", "variante_espana", 1,
          "En Amérique latine : « tomar el carro » (« coger » est vulgaire dans plusieurs pays)."),
        E("el móvil", "el celular", "variante_espana", 1,
          "En Amérique latine : « el celular »."),
        E("vosotros, en México, hacéis", "ustedes, en México, hacen", "variante_espana", 1,
          "En Amérique latine : « ustedes » (+ 3e personne du pluriel)."),
        E("Hoy he ido a la oficina", "Hoy fui a la oficina", "variante_espana", 1,
          "En Amérique latine, le prétérit s'emploie aussi pour aujourd'hui : « hoy fui »."),
        E("ir en una tienda", "ir a una tienda", "preposiciones", 1,
          "Déplacement : « ir a »."),
        E("quiere que vamos", "quiere que vayamos", "subjuntivo", 2,
          "Après « querer que » : subjonctif « vayamos »."),
        E("Vale, ya veremos", "Bueno, ya veremos", "variante_espana", 1,
          "« Vale » est typique d'Espagne ; en Amérique latine : « bueno », « ok », « dale »."),
    ],
    "notas_referencia": {
        "listening": 14, "fluency": 14, "grammar": 13.5, "vocabulary": 14,
        "pronunciation": 13, "interaction": 14.5,
    },
}

# ---------------------------------------------------------------------------
# 5. B2
# ---------------------------------------------------------------------------

B2 = {
    "tipo_sesion": "conversacion",
    "nivel_objetivo": "B2.1",
    "nivel_actual": "B2.1",
    "historial": [
        {"listening": 14.5, "fluency": 14.5, "grammar": 14, "vocabulary": 15,
         "pronunciation": 13, "interaction": 14.5},
    ],
    "mision": None,
    "lines": [
        T("¡Hola, Cantin! Hoy te propongo un tema: las redes sociales. ¿Crees que nos hacen más "
          "felices o más infelices?"),
        U("Buena pregunta. Yo diría que depende mucho del uso que se les dé. Por un lado, "
          "permiten mantener el contacto con gente que vive lejos, lo cual es genial; por otro "
          "lado, creo que fomentan la comparación constante, y eso puede generar mucha "
          "ansiedad, sobre todo en los adolescentes."),
        T("Interesante. ¿Tú has sentido esa presión alguna vez?"),
        U("Sí, la verdad es que sí. Hace unos años pasaba horas en Instagram mirando las "
          "vacaciones de los demás y me sentía fatal, como si mi vida fuera aburrida. Así que "
          "decidí borrar la aplicación del celular y desde entonces me siento mucho más "
          "tranquilo."),
        T("¿Y no extrañas nada?"),
        U("A veces me pierdo algunas noticias de mis amigos, es cierto. Pero si algo es "
          "realmente importante, me lo cuentan directamente. Además, ahora leo mucho más; el "
          "año pasado leí casi veinte libros, cosa que antes era impensable."),
        T("¡Veinte libros! Oye, y sobre la inteligencia artificial, ¿qué opinas? Hay quien dice "
          "que va a reemplazar muchos trabajos."),
        U("Es un tema que me preocupa bastante, la verdad. No creo que la inteligencia "
          "artificial vaya a reemplazar todos los trabajos, pero sí que va a transformar "
          "muchos. Lo que me inquieta es que los gobiernos no están preparados para regularla. "
          "Si hubieran actuado antes, tendríamos reglas más claras hoy."),
        T("¿Y en tu trabajo ya la usan?"),
        U("Sí, la usamos para escribir código más rápido. Es muy eficaz, aunque hay que revisar "
          "todo lo que propone, porque a veces se equivoca de manera muy convincente. Mi jefe "
          "quería que la usáramos para todo, pero le expliqué que no era una buena idea por "
          "razones de seguridad."),
        T("Muy sensato. ¿Y crees que deberían enseñar a usar la IA en las escuelas?"),
        U("Sin duda. Me parece fundamental que los alumnos aprendan a usarla de forma crítica, "
          "igual que aprendimos a buscar información en internet. Prohibirla sería absurdo; "
          "sería como prohibir las calculadoras hace cuarenta años. Pero los profesores "
          "necesitan formación por eso."),
        T("Buen punto. Cambiando de tema, ¿qué harías si un día ganaras la lotería?"),
        U("Ay, siempre sueño con eso. Primero, dejaría de trabajar unos meses y recorrería "
          "América Latina con calma, sin prisas. Luego, me gustaría invertir en algún proyecto "
          "social, por ejemplo una escuela en una zona rural. Y claro, le compraría una casa a "
          "mis padres."),
        T("¡Qué generoso! ¿Por qué América Latina?"),
        U("Porque me fascina su diversidad. En el mismo continente tienes desiertos, selvas, "
          "glaciares... y una mezcla cultural increíble. Además, desde que empecé a aprender "
          "español, tengo ganas de conocer los países donde se habla de verdad, no solo a "
          "través de los libros. Cuando era chico, ya soñaba con ir a Perú para ver Machu "
          "Picchu."),
        T("Me encanta. Bueno, para terminar, ¿qué consejo le darías a alguien que empieza a "
          "aprender español?"),
        U("Le diría que no tenga miedo de equivocarse y que hable lo más posible, aunque sea "
          "con errores. Y que escuche pódcasts o música en español todos los días, porque eso "
          "ayuda muchísimo a acostumbrar el oído. Ah, y que no se preocupe si al principio no "
          "entiende nada, es completamente normal."),
        T("¡Excelentes consejos! Fue una conversación muy rica."),
        U("Gracias a ti, Profe. Me encantó el tema. ¿La próxima vez podemos hablar de política? "
          "Me interesa saber cómo funciona el sistema en México."),
        T("¡Claro! Lo preparamos para la próxima."),
    ],
    "errors": [
        E("formación por eso", "formación para eso", "por_para", 1,
          "But : « para eso »."),
        E("le compraría una casa a mis padres", "les compraría una casa a mis padres",
          "pronombres", 1, "« a mis padres » est pluriel : « les »."),
    ],
    "notas_referencia": {
        "listening": 15, "fluency": 15.5, "grammar": 15, "vocabulary": 15.5,
        "pronunciation": 13.5, "interaction": 15,
    },
}

# ---------------------------------------------------------------------------
# 6. Examen de départ (placement), 5 sections ; élève de niveau B1.1 environ
# ---------------------------------------------------------------------------

PLACEMENT = {
    "tipo_sesion": "examen_placement",
    "nivel_objetivo": "A1.1",
    "nivel_actual": "A1.1",
    "historial": [],
    "mision": None,
    "metricas": {"aciertos_comprension": "2/3"},
    "lines": [
        T("Hola, buenas tardes. Soy Profe, tu examinador. El examen dura unos veinte minutos, "
          "en cinco partes. No pasa nada si dudas. Para empezar, ¿cómo te llamas y de dónde "
          "eres?", "charla"),
        U("Buenas tardes. Me llamo Cantin, soy francés, de Lyon, pero vivo en París desde hace "
          "seis años.", "charla"),
        T("Muy bien, gracias. ¿A qué te dedicas?", "charla"),
        U("Trabajo en una empresa de informática. Soy ingeniero, desarrollo aplicaciones para "
          "bancos. Es un trabajo interesante pero a veces estresante.", "charla"),
        T("Entiendo. ¿Y por qué aprendes español?", "charla"),
        U("Porque me encanta viajar y el año pasado fui a México con mi novia. Me gustó mucho "
          "el país, pero no podía hablar con la gente, entonces decidí aprender. También tengo "
          "un colega colombiano.", "charla"),
        T("De acuerdo. ¿Y qué hiciste en tus últimas vacaciones?", "charla"),
        U("En agosto fuimos a Portugal, a Lisboa. Visitamos la ciudad, comimos mucho pescado y "
          "fuimos a la playa. Hacía mucho calor, casi cuarenta grados.", "charla"),
        T("Muy bien, gracias. Ahora te voy a contar una pequeña historia. Escucha bien, después "
          "te haré unas preguntas. El año pasado, Lucía, una enfermera de Guadalajara, decidió "
          "ir a trabajar en bicicleta para ahorrar dinero. El primer día salió de casa a las "
          "siete, pero empezó a llover muy fuerte y llegó al hospital completamente mojada. Su "
          "jefe, en vez de enojarse, le prestó ropa seca y le dijo que admiraba su valor. Desde "
          "entonces, Lucía sigue yendo en bicicleta, pero siempre lleva un impermeable en la "
          "mochila. Primera pregunta: ¿por qué decidió Lucía ir al trabajo en bicicleta?",
          "comprension"),
        U("Para ahorrar dinero.", "comprension"),
        T("Vale. ¿Qué pasó el primer día?", "comprension"),
        U("Eh... salió a las siete y... llovió mucho. Llegó al hospital muy... mojada. Y su "
          "jefe estaba enojado con ella.", "comprension"),
        T("De acuerdo. Y la última: ¿qué crees que aprendió Lucía de esa experiencia?",
          "comprension"),
        U("Creo que aprendió que hay que estar preparada. Ahora siempre lleva un impermeable.",
          "comprension"),
        T("Muy bien, gracias. Ahora vamos a hablar un poco de ti. ¿Cómo era tu vida cuando "
          "eras niño?", "gramatica"),
        U("Cuando era niño, vivía en un pueblo cerca de Lyon. Iba a la escuela a pie y jugaba "
          "al fútbol con mis amigos todos los días después de la escuela. Mi madre era "
          "profesora y mi padre trabajaba en una fábrica.", "gramatica"),
        T("Entiendo. ¿Y qué has hecho esta semana que te haya gustado?", "gramatica"),
        U("Esta semana he ido al cine con mi novia. Hemos visto una película argentina muy "
          "divertida. También he empezado un libro nuevo.", "gramatica"),
        T("De acuerdo. Imagina que un amigo quiere visitar París. ¿Qué le recomiendas?",
          "gramatica"),
        U("Le recomiendo que visita el barrio del Marais y que come en un pequeño restaurante. "
          "Es importante que no va a los lugares muy turísticos porque son muy caros.",
          "gramatica"),
        T("Vale. ¿Y qué harías si tuvieras un mes de vacaciones?", "gramatica"),
        U("Si tengo un mes de vacaciones, viajaría a Argentina y Chile. Me gustaría ver la "
          "Patagonia y los glaciares. También aprendería a bailar tango.", "gramatica"),
        T("Muy bien. ¿Qué planes tienes para el año que viene?", "gramatica"),
        U("El año que viene voy a cambiar de trabajo, creo. Y quiero mejorar mi español para "
          "poder trabajar con clientes de América Latina. Ojalá puedo ir a México otra vez.",
          "gramatica"),
        T("De acuerdo, gracias. Ahora vamos a hacer un juego de rol. Tú estás en un hotel en "
          "Cartagena y el aire acondicionado de tu habitación no funciona. Yo soy el "
          "recepcionista. Buenas noches, ¿en qué le puedo ayudar?", "rol"),
        U("Buenas noches. Tengo un problema con mi habitación, la doscientos cuatro. El aire "
          "acondicionado no funciona y hace mucho calor. No puedo dormir.", "rol"),
        T("Lo siento mucho, señor. El técnico ya se fue a su casa. Mañana por la mañana lo "
          "puede revisar.", "rol"),
        U("Mañana es demasiado tarde, hace treinta grados en la habitación. ¿Es posible cambiar "
          "de habitación esta noche?", "rol"),
        T("Déjeme ver... Solo nos queda una habitación sin vista al mar. ¿Le parece bien?",
          "rol"),
        U("Bueno, no es ideal, porque pagué por una habitación con vista al mar. ¿Pueden hacer "
          "un descuento?", "rol"),
        T("Puedo ofrecerle el desayuno gratis mañana.", "rol"),
        U("Vale, está bien. Muchas gracias por su ayuda. ¿Alguien puede ayudarme con las "
          "maletas?", "rol"),
        T("Muy bien, gracias. Última parte. ¿Qué es mejor, en tu opinión: vivir en una gran "
          "ciudad o en el campo?", "opinion"),
        U("Para mí, es mejor vivir en una gran ciudad, por lo menos ahora. Hay más trabajo, más "
          "cultura, cines, museos... Pero también hay problemas, como la contaminación y el "
          "ruido. Y los departamentos son muy caros en París.", "opinion"),
        T("Entiendo. Pero mucha gente dice que en el campo la vida es más sana. ¿Qué opinas?",
          "opinion"),
        U("Es verdad, en el campo el aire es más limpio y la gente es menos estresada. Pero yo "
          "me aburro rápidamente en el campo. Quizás cuando seré mayor, voy a vivir en el "
          "campo, con un jardín.", "opinion"),
        T("¿Y crees que el teletrabajo puede cambiar esa situación?", "opinion"),
        U("Sí, creo que sí. Con el teletrabajo, la gente puede vivir lejos de la ciudad y "
          "trabajar desde casa. Mi colega hizo eso, se mudó a Bretaña el año pasado y está muy "
          "feliz. Pero no es posible para todos los trabajos, por ejemplo los médicos o los "
          "camareros.", "opinion"),
        T("Muy bien, gracias. El examen ha terminado.", "opinion"),
    ],
    "errors": [
        E("que visita el barrio", "que visite el barrio", "subjuntivo", 2,
          "Après « recomendar que » : subjonctif."),
        E("que come en", "que coma en", "subjuntivo", 2,
          "Après « recomendar que » : subjonctif."),
        E("que no va a los lugares", "que no vaya a los lugares", "subjuntivo", 2,
          "Après « es importante que » : subjonctif."),
        E("Si tengo un mes", "Si tuviera un mes", "subjuntivo", 2,
          "Hypothèse avec conditionnel : « si + subjonctif imparfait »."),
        E("Ojalá puedo", "Ojalá pueda", "subjuntivo", 2, "Après « ojalá » : subjonctif."),
        E("es menos estresada", "está menos estresada", "ser_estar", 2,
          "État : « estar estresado »."),
        E("cuando seré mayor", "cuando sea mayor", "subjuntivo", 2,
          "« cuando » + futur → subjonctif présent (calque de « quand je serai »)."),
        E("Pueden hacer un descuento", "¿Me pueden hacer un descuento?", "pronombres", 1,
          "Il manque le bénéficiaire : « me »."),
    ],
    "notas_referencia": {
        "listening": 11.5, "fluency": 12, "grammar": 11, "vocabulary": 12,
        "pronunciation": 12, "interaction": 12,
    },
    "nivel_esperado": "B1.1",
}

DATASET = {
    "a2_debil": A2_DEBIL,
    "a2_plus": A2_PLUS,
    "b1": B1,
    "b1_plus_espana": B1_PLUS,
    "b2": B2,
    "examen_placement": PLACEMENT,
}
PROFILE_OF = {"b1_plus_espana": "b1_plus", "examen_placement": "placement"}


# ---------------------------------------------------------------------------
# Construction
# ---------------------------------------------------------------------------


def _timed_lines(lines: list[tuple], profile: dict) -> list[dict]:
    """Horodatages déterministes : débit du profil, hésitations « ... » = +1,2 s chacune."""
    t = 0.0
    out = []
    for i, (speaker, text, section) in enumerate(lines):
        words = len(text.split())
        if speaker == "teacher":
            t += 0.6
            duration = words * 60 / TEACHER_WPM
            row = {"speaker": speaker, "text": text}
        else:
            hesitations = text.count("...")
            t += profile["long_gap"] if hesitations else profile["gap"]
            duration = words * 60 / profile["wpm"] + 1.2 * hesitations
            # Petite variation déterministe de la confiance autour de la moyenne du profil.
            confidence = round(profile["conf"] + ((i * 7) % 5 - 2) * 0.01, 2)
            row = {"speaker": speaker, "text": text, "confianza": confidence}
        row["start"] = round(t, 1)
        t += duration
        row["end"] = round(t, 1)
        if section:
            row["seccion"] = section
        out.append(row)
    return out


def _errors(lines: list[tuple], errors: list[dict]) -> list[dict]:
    out = []
    for n, e in enumerate(errors, start=1):
        turn = next(
            (
                i
                for i, (speaker, text, _) in enumerate(lines)
                if speaker == "user" and i >= e["after"] and e["original"] in text
            ),
            None,
        )
        if turn is None:
            raise ValueError(f"Fragment introuvable dans la transcription : {e['original']!r}")
        out.append(
            {
                "id": f"e{n}",
                "original": e["original"],
                "correction": e["correction"],
                "explanationFr": e["explanationFr"],
                "category": e["category"],
                "severity": e["severity"],
                "turnIndex": turn,
            }
        )
    return out


def build() -> list[Path]:
    written = []
    for name, spec in DATASET.items():
        profile = PROFILES[PROFILE_OF.get(name, name)]
        doc = {
            "tipo_sesion": spec["tipo_sesion"],
            "nivel_objetivo": spec["nivel_objetivo"],
            "nivel_actual": spec["nivel_actual"],
            "historial": spec["historial"],
            "mision": spec["mision"],
            "transcripcion": _timed_lines(spec["lines"], profile),
            "errores": _errors(spec["lines"], spec["errors"]),
            "metricas": spec.get("metricas", {}),
            "notas_referencia": spec["notas_referencia"],
            "tolerancia": TOLERANCE,
        }
        if "nivel_esperado" in spec:
            doc["nivel_esperado"] = spec["nivel_esperado"]
        path = OUT_DIR / f"{name}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        written.append(path)
    return written


if __name__ == "__main__":
    for p in build():
        print(p.name)
