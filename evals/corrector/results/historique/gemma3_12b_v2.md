## Correcteur — gemma3:12b (avec LanguageTool)

- Phrases : 129 (32 sans erreur) ; échecs du LLM : 0
- **Précision : 0.85** (63/74 cartes justes)
- **Rappel : 0.62** (63/101 erreurs trouvées)
- **Fausses alertes sur les phrases correctes : 3.1%** (1/32)
- Catégorie juste parmi les cartes justes : 39/63
- Corrections douteuses (écartées par la revérification LanguageTool) : 0
- **Latence moyenne : 3.76 s** par phrase (médiane 3.47 s, max 17.89 s ; dont LanguageTool 246 ms en moyenne)

| Catégorie | Précision | Cartes | Rappel | Attendues | Douteuses |
|---|---|---|---|---|---|
| ser_estar |  0.67 | 2/3 |  0.40 | 2/5 | 0 |
| por_para |  1.00 | 2/2 |  0.75 | 3/4 | 0 |
| preterito_imperfecto |  0.88 | 7/8 |  0.80 | 4/5 | 0 |
| preterito_perfecto |  0.67 | 4/6 |  1.00 | 4/4 | 0 |
| subjuntivo |  0.88 | 7/8 |  0.67 | 4/6 | 0 |
| condicional |   -   | 0/0 |  0.75 | 3/4 | 0 |
| conjugacion |  1.00 | 5/5 |  1.00 | 5/5 | 0 |
| concordancia |  0.80 | 4/5 |  0.80 | 4/5 | 0 |
| articulos |  1.00 | 4/4 |  0.50 | 2/4 | 0 |
| preposiciones |  1.00 | 4/4 |  0.60 | 3/5 | 0 |
| pronombres |  1.00 | 2/2 |  0.75 | 3/4 | 0 |
| gustar |  1.00 | 2/2 |  0.75 | 3/4 | 0 |
| imperativo |  1.00 | 1/1 |  1.00 | 4/4 | 0 |
| orden_palabras |  0.50 | 1/2 |  0.67 | 2/3 | 0 |
| falsos_amigos |  0.88 | 7/8 |  0.75 | 3/4 | 0 |
| galicismo |  1.00 | 2/2 |  0.50 | 3/6 | 0 |
| lexico_impreciso |  0.71 | 5/7 |  0.33 | 1/3 | 0 |
| registro |  0.50 | 1/2 |  1.00 | 3/3 | 0 |
| uso_frances |  1.00 | 1/1 |  0.50 | 2/4 | 0 |
| variante_espana |  1.00 | 2/2 |  0.12 | 2/16 | 0 |
| otro |   -   | 0/0 |  1.00 | 3/3 | 0 |
| **total** |  0.85 | 63/74 |  0.62 | 63/101 | 0 |

### Fausses corrections

- « Si hubiera sabido que venías, te habría preparado algo de comer. » : « habría preparado » → « habría hecho » (lexico_impreciso)
- « Esta mañana he ido al gimnasio con un amigo y estoy muerto. » : « he ido » → « fui » (preterito_perfecto)
- « Esta mañana he ido al gimnasio con un amigo y estoy muerto. » : « estoy muerto » → « estoy muy cansado » (lexico_impreciso)
- « Perdí mi móvil en el metro y no lo encontré. » : « no lo encontré » → « no lo pude encontrar » (falsos_amigos)
- « Quiero comprarme un coche nuevo, pero es muy caro. » : « es muy caro » → « está muy caro » (ser_estar)
- « Esta tarde he visto a Laura en el centro y me ha contado que se casa. » : « he visto » → « vi » (preterito_perfecto)
- « Cuando fui pequeño, vivía en un pueblo cerca de Grenoble. » : « vivía » → « viví » (preterito_imperfecto)
- « Mañana yo pono la mesa y tú lavas los platos. » : « lavas los platos » → « laves los platos » (subjuntivo)
- « Pues mira, güey, necesito el trabajo porque me interesa mucho el sector. » : « necesito el trabajo porque me interesa mucho el sector » → « necesito el trabajo porque el sector me interesa mucho. » (orden_palabras)
- « Estimado Diego, le agradezco su amable invitación, con gusto asistiré. » : « con gusto asistiré » → « con gusto iré » (registro)
- « Ayer compré una voiture nueva y estoy muy contento. » : « estoy muy contento » → « estoy muy contento/a » (concordancia)

### Erreurs manquées

- « Mi ordenador es muy viejo y va muy lento. » : « ordenador » (variante_espana)
- « Esta mañana he ido al gimnasio con un amigo y estoy muerto. » : « he ido » (variante_espana)
- « Vale, entonces nos vemos a las ocho delante del cine. » : « Vale » (variante_espana)
- « Perdí mi móvil en el metro y no lo encontré. » : « móvil » (variante_espana)
- « Quiero comprarme un coche nuevo, pero es muy caro. » : « coche » (variante_espana)
- « Alquilé un piso pequeño cerca de la universidad. » : « piso » (variante_espana)
- « Tengo que conducir dos horas para ir al trabajo. » : « conducir » (variante_espana)
- « Fuimos a la playa y bebimos zumo de naranja. » : « zumo » (variante_espana)
- « Mis amigos son muy majos, te van a caer bien. » : « majos » (variante_espana)
- « Vale, pero tenéis que traer algo de beber. » : « Vale » (variante_espana)
- « Vale, pero tenéis que traer algo de beber. » : « tenéis » (variante_espana)
- « Esta tarde he visto a Laura en el centro y me ha contado que se casa. » : « he visto » (variante_espana)
- « Esta tarde he visto a Laura en el centro y me ha contado que se casa. » : « me ha contado » (variante_espana)
- « Mi ordenador es roto desde ayer. » : « ordenador » (variante_espana)
- « Hoy soy muy nervioso porque tengo una entrevista de trabajo. » : « soy muy nervioso » (ser_estar)
- « Mi hermana es embarazada de seis meses. » : « es embarazada » (ser_estar)
- « La reunión está en la sala tres a las diez. » : « está en la sala » (ser_estar)
- « Gracias para todo, me ayudaste mucho. » : « Gracias para todo » (por_para)
- « Cuando fui pequeño, vivía en un pueblo cerca de Grenoble. » : « Cuando fui pequeño » (preterito_imperfecto)
- « No pienso que es una buena solución. » : « no pienso que es » (subjuntivo)
- « Te llamo en cuanto llego a casa. » : « en cuanto llego » (subjuntivo)
- « Me gustaría que me ayudarías con la tarea. » : « me ayudarías » (condicional)
- « La gente son muy amables aquí. » : « La gente son muy amables » (concordancia)
- « Me duele mi cabeza desde esta mañana. » : « Me duele mi cabeza » (articulos)
- « El próximo año quiero ser un traductor. » : « ser un traductor » (articulos)
- « Pienso mucho de mi familia cuando estoy lejos. » : « Pienso mucho de » (preposiciones)
- « Visité mis abuelos el fin de semana. » : « Visité mis abuelos » (preposiciones)
- « Compré un regalo para mi mamá y voy a darle mañana. » : « voy a darle » (pronombres)
- « Yo encanto viajar. » : « Yo encanto » (gustar)
- « Es una película muy buena, la mejor que he jamás visto. » : « he jamás visto » (orden_palabras)
- « Mis parientes viven en Burdeos, mi papá es profesor y mi mamá es enfermera. » : « Mis parientes » (falsos_amigos)
- « Ahora estoy en tren de preparar la cena. » : « estoy en tren de preparar » (galicismo)
- « Me hice mal en la rodilla jugando fútbol. » : « Me hice mal en la rodilla » (galicismo)
- « Al nivel de la comida, prefiero la comida peruana. » : « Al nivel de la comida » (galicismo)
- « Voy a hacer una carta a mi abuela para su cumpleaños. » : « hacer una carta » (lexico_impreciso)
- « Te voy a decir una historia muy divertida. » : « decir una historia » (lexico_impreciso)
- « Mi hermano trabaja como plombier en Lyon. » : « plombier » (uso_frances)
- « Tengo que ir al pressing para recoger mi chaqueta. » : « pressing » (uso_frances)
