"""Own-word lines for the 24 approved M9 cards. Facts stay inside G1."""

from __future__ import annotations

from collections.abc import Iterator

# section_id -> (english, portuguese). No torque numbers and no manual quotation.
TEXT: dict[str, tuple[str, str]] = {
    "G1-T01": (
        (
            "On the six-month inspection, the track-adjuster cylinder body is logged "
            "separately from the bolts and other hardware. Cracks, leaks, and hardware that "
            "is loose or absent are each their own finding. Physical damage and class III "
            "leakage count as a failed item."
        ),
        (
            "A inspeção semestral trata o corpo do cilindro do ajustador e a ferragem como "
            "achados separados: trinca, vazamento e peça solta ou faltante. Dano e vazamento "
            "classe III entram como falha."
        ),
    ),
    "G1-T02": (
        (
            "The semiannual final-drive and sprocket check looks for leaks, cracks, "
            "and the condition of the hardware. A crack in either final-drive flange is a defect."
        ),
        (
            "A verificação semestral do comando final e da roda dentada cobre vazamento, "
            "trinca e o estado da ferragem. Trinca em qualquer flange do comando final é defeito."
        ),
    ),
    "G1-T03": (
        (
            "Track wear can keep tension from holding. The chart also points to grease "
            "leaving the adjuster valves, a valve that sticks or is damaged, and a cracked cylinder."
        ),
        (
            "O desgaste da esteira pode impedir que a tensão se mantenha. O quadro também "
            "aponta graxa saindo das válvulas do ajustador, válvula presa ou danificada e cilindro trincado."
        ),
    ),
    "G1-T04": (
        (
            "The manual prohibits driving the vehicle to refit a thrown track because this "
            "can damage the track and suspension. When tension cannot be set, the chart looks "
            "at the shoe count on the affected side."
        ),
        (
            "O manual proíbe recolocar a esteira dirigindo a máquina, pois isso pode "
            "danificar a esteira e a suspensão. Quando a tensão não se ajusta, o quadro "
            "considera a quantidade de sapatas do lado afetado."
        ),
    ),
    "G1-T05": (
        (
            "The chart separates damaged retainers and loose or missing fasteners from "
            "breakage in the track itself. That inspection covers each shoe and its pin, "
            "bushing, and center guide."
        ),
        (
            "O quadro separa retentor danificado e fixador solto ou ausente da quebra na "
            "própria esteira. Essa inspeção cobre cada sapata e seu pino, bucha e guia central."
        ),
    ),
    "G1-T06": (
        "After a thrown track, a missing wear ring on a roadwheel is a defect.",
        "Depois que a esteira sai, um anel de desgaste ausente na roda de apoio é defeito.",
    ),
    "G1-T07": (
        (
            "The sprocket check covers teeth that are worn, bent, or missing, and nuts or "
            "bolts that are missing. A bent or broken final-drive stud is a separate finding "
            "for direct support."
        ),
        (
            "A inspeção da roda dentada cobre dentes gastos, tortos ou faltantes e porcas ou "
            "parafusos ausentes. Prisioneiro do comando final torto ou partido é achado separado, "
            "de apoio direto."
        ),
    ),
    "G1-T08": (
        "When a track is thrown, replacement of the final-drive bolt is direct-support work.",
        "Com a esteira fora, a troca do parafuso do comando final cabe ao apoio direto.",
    ),
    "G1-T09": (
        (
            "If the adjuster piston rod has moved after a thrown track, the chart sends the "
            "reader to malfunction 26. That observation alone does not name a failed part."
        ),
        (
            "Se a haste do pistão do ajustador mudou de posição depois da saída da esteira, "
            "o quadro remete à falha 26. Só essa observação não indica qual peça falhou."
        ),
    ),
    "G1-H01": (
        (
            "The semiannual tank check covers physical damage and fluid loss, and it treats "
            "hose cracking or deterioration on its own. Do not disconnect the system while "
            "it is still under pressure."
        ),
        (
            "A verificação semestral do tanque cobre dano físico e perda de fluido, e trata "
            "rachadura ou deterioração da mangueira à parte. Não desconectar o sistema enquanto "
            "ele ainda estiver sob pressão."
        ),
    ),
    "G1-H02": (
        (
            "For an actuator accumulator, visible damage or leakage is separate from failure "
            "to hold a charge. Rotary-actuator checks also cover loose mounting screws, cracks, "
            "and oil loss."
        ),
        (
            "No acumulador do atuador, dano ou vazamento visível é distinto da falha em manter "
            "a carga. No atuador rotativo também se olham parafusos de fixação soltos, trincas "
            "e perda de óleo."
        ),
    ),
    "G1-H03": (
        (
            "The pump inspection treats external connections and the housing as leak sites, "
            "and it names two mount failures: torn or cut rubber, or rubber that lets metal touch."
        ),
        (
            "A inspeção da bomba trata conexões externas e a carcaça como pontos de vazamento "
            "e cita duas falhas do apoio: borracha rasgada ou cortada, ou borracha que deixa "
            "metal encostar em metal."
        ),
    ),
    "G1-H04": (
        (
            "The manual prohibits PTFE tape on hydraulic fittings because fragments can reach "
            "valves and actuators. Dirt at a joint or an open hose end can contaminate the "
            "circuit. Sealant inside the circuit can cause component failure."
        ),
        (
            "O manual proíbe usar fita de PTFE nas conexões hidráulicas porque fragmentos "
            "podem chegar a válvulas e atuadores. Sujeira em juntas ou pontas de mangueira "
            "abertas pode contaminar o circuito. Vedante dentro do circuito pode causar "
            "falhas."
        ),
    ),
    "G1-H05": (
        (
            "The taper marks a national pipe thread fitting, and that joint seals with sealant. "
            "Sealant on the leading threads can enter the circuit and cause failures."
        ),
        (
            "O cone identifica uma conexão de rosca de tubo nacional, e a vedação depende de "
            "vedante. Vedante nas primeiras roscas pode entrar no circuito e causar falhas."
        ),
    ),
    "G1-H06": (
        (
            "A scratch on either face of a 37-degree flare joint can break the seal where the "
            "fittings meet."
        ),
        (
            "Um risco em qualquer face de uma junta alargada de 37 graus pode comprometer a "
            "vedação no encontro das conexões."
        ),
    ),
    "G1-H07": (
        (
            "A straight-thread boss seals by squeezing an O-ring into the recess above the "
            "female threads. A ring left on the threads can be damaged, and a nick or cut "
            "ruins the seal."
        ),
        (
            "A conexão de rosca reta veda ao comprimir um anel no rebaixo acima da rosca fêmea. "
            "Um anel que fica na rosca pode ser danificado, e um corte ou entalhe estraga a vedação."
        ),
    ),
    "G1-H08": (
        "A leak at a flareless joint can come from a ferrule that has lost its shape.",
        "Um vazamento numa conexão sem alargamento pode vir de uma anilha deformada.",
    ),
    "G1-H09": (
        (
            "A four-bolt split flange can leak when the packing between the flange head and "
            "the port face is cut."
        ),
        (
            "Um flange partido de quatro parafusos pode vazar quando a gaxeta entre a cabeça "
            "do flange e a face da porta está cortada."
        ),
    ),
    "G1-D01": (
        (
            "Looking alone can leave a hydraulic fault unexplained. Noises and observed motion "
            "are extra clues, and the charts do not cover every fault."
        ),
        (
            "Só o exame visual pode deixar a causa de uma falha hidráulica em aberto. Ruídos e "
            "o movimento observado são pistas adicionais, e os quadros não cobrem toda falha."
        ),
    ),
    "G1-D02": (
        (
            "Class I is a wet or stained surface with no drop. Class II is a drop that forms "
            "and stays attached. Class III is a drop that falls."
        ),
        (
            "Classe I é superfície úmida ou manchada, sem gota. Classe II é uma gota que se "
            "forma e permanece presa. Classe III é uma gota que cai."
        ),
    ),
    "G1-D03": (
        "During hydraulic troubleshooting, trapped debris can explain a mechanism that binds.",
        "No diagnóstico hidráulico, detrito preso pode explicar um mecanismo que trava.",
    ),
    "G1-D04": (
        "When oil shows outside the vehicle, final-drive diagnosis focuses on the drain plug.",
        (
            "Quando aparece óleo fora do veículo, o diagnóstico do comando final concentra-se "
            "no bujão de dreno."
        ),
    ),
    "G1-D05": (
        (
            "A small amount of oil at the rear breather is allowed. The entries cover an "
            "overfilled steer unit, oil in the vent line, and a possible restriction in the "
            "winch-motor return lines."
        ),
        (
            "Uma pequena quantidade de óleo no respiro traseiro é admitida. As entradas cobrem "
            "unidade de direção com excesso de óleo, óleo na linha de respiro e uma possível "
            "restrição nas linhas de retorno do motor do guincho."
        ),
    ),
    "G1-D06": (
        (
            "When oil leaves through the hydraulic breather, the chart points at the fluid "
            "level in the reservoir. That entry does not name a failed component."
        ),
        (
            "Quando o óleo sai pelo respiro hidráulico, o quadro aponta o nível no reservatório. "
            "Essa entrada não indica um componente que tenha falhado."
        ),
    ),
}

# Distinctive phrases, accent-folded at match time. Not a copy of the manual.
ALIASES: dict[str, tuple[str, ...]] = {
    "G1-T01": ("track adjuster cylinder", "cilindro do ajustador"),
    "G1-T02": ("final drive flange", "flanges do comando final"),
    "G1-T03": ("track tension", "tensao da esteira"),
    "G1-T04": ("thrown track", "esteira que saiu"),
    "G1-T05": ("track retainer", "retentores da esteira"),
    "G1-T06": ("wear ring", "anel de desgaste"),
    "G1-T07": ("sprocket teeth", "dentes da roda dentada"),
    "G1-T08": ("final drive bolt", "parafuso do comando final"),
    "G1-T09": ("adjuster rod", "haste do ajustador"),
    "G1-H01": ("hydraulic tank", "vazamento do tanque"),
    "G1-H02": ("rotary actuator", "acumulador do atuador"),
    "G1-H03": ("compensating pump", "bomba compensadora"),
    "G1-H04": ("thread tape", "contaminacao nas conexoes"),
    "G1-H05": ("tapered pipe", "rosca conica"),
    "G1-H06": ("flared joint", "junta alargada"),
    "G1-H07": ("o-ring boss", "anel de vedacao da rosca"),
    "G1-H08": ("flareless", "anilha"),
    "G1-H09": ("split flange", "flange partido"),
    "G1-D01": ("visual hydraulic", "diagnostico visual"),
    "G1-D02": ("class iii", "classe de vazamento"),
    "G1-D03": ("mechanical binding", "travamento mecanico"),
    "G1-D04": ("drain plug", "bujao de dreno"),
    "G1-D05": ("rear breather", "respiro traseiro"),
    "G1-D06": ("hydraulic breather", "respiro hidraulico"),
}

TOPICS: dict[str, tuple[str, ...]] = {
    "Track": ("track", "tracks", "esteira", "esteiras", "lagarta"),
    "Hydraulics": ("hydraulic", "hydraulics", "hidraulico", "hidraulica"),
    "Diagnostics": ("diagnostic", "diagnostics", "diagnostico"),
}

# Short graph labels distilled from TEXT, never from a visitor's question.
# Portuguese title, then bilingual finding, component and check. These are
# associations in a card, not diagnoses. Omit observations a card does not make.
DETAILS = {
    "G1-T01": (
        "Estado do cilindro do ajustador da esteira",
        "Cracks or leaks|Trincas ou vazamentos",
        "Adjuster cylinder|Cilindro do ajustador",
        "Body and fasteners|Corpo e fixadores",
    ),
    "G1-T02": (
        "Flanges do comando final e fixação da roda dentada",
        "Flange crack|Trinca no flange",
        "Final drive|Comando final",
        "Both flanges|Ambos os flanges",
    ),
    "G1-T03": (
        "Esteira que perde a tensão",
        "Loss of track tension|Perda de tensão da esteira",
        "Adjuster valves|Válvulas do ajustador",
        "Grease loss, sticking or damage|Perda de graxa, travamento ou dano",
    ),
    "G1-T04": (
        "Saída da esteira e limites de ajuste",
        "Tension cannot be set|Tensão que não se ajusta",
        "Track|Esteira",
        "Shoe count on the affected side|Quantidade de sapatas do lado afetado",
    ),
    "G1-T05": (
        "Retentores e quebras na esteira",
        "Track breakage|Quebra na esteira",
        "Track shoe|Sapata da esteira",
        "Pin, bushing and center guide|Pino, bucha e guia central",
    ),
    "G1-T06": (
        "Anéis de desgaste da roda de apoio após saída da esteira",
        "Thrown track|Saída da esteira",
        "Roadwheel|Roda de apoio",
        "Missing wear ring|Ausência do anel de desgaste",
    ),
    "G1-T07": (
        "Dentes da roda dentada e prisioneiros do comando final",
        "Tooth wear|Desgaste dos dentes",
        "Sprocket|Roda dentada",
        "Worn, bent or missing teeth|Dentes gastos, tortos ou ausentes",
    ),
    "G1-T08": (
        "Responsável pela troca do parafuso do comando final",
        "Thrown track|Saída da esteira",
        "Final drive bolt|Parafuso do comando final",
        "",
    ),
    "G1-T09": (
        "Movimento da haste do ajustador após saída da esteira",
        "Thrown track|Saída da esteira",
        "Adjuster rod|Haste do ajustador",
        "Change in position|Mudança de posição",
    ),
    "G1-H01": (
        "Vazamentos no tanque e estado das mangueiras",
        "Fluid loss|Perda de fluido",
        "Tank|Tanque",
        "Damage and leakage|Danos e vazamentos",
    ),
    "G1-H02": (
        "Estado dos atuadores rotativos e do acumulador",
        "Loss of charge|Perda de carga",
        "Actuator accumulator|Acumulador do atuador",
        "Charge retention|Retenção de carga",
    ),
    "G1-H03": (
        "Bomba compensadora e isolamento do suporte",
        "Leakage|Vazamento",
        "Compensating pump|Bomba compensadora",
        "Connections and housing|Conexões e carcaça",
    ),
    "G1-H04": (
        "Contaminação nas conexões hidráulicas",
        "Debris in the circuit|Detritos no circuito",
        "Hydraulic connections|Conexões hidráulicas",
        "Dirt and open hose ends|Sujeira e pontas de mangueira abertas",
    ),
    "G1-H05": (
        "Roscas cônicas de tubo",
        "",
        "Tapered fitting|Conexão cônica",
        "Sealant on leading threads|Vedante nas primeiras roscas",
    ),
    "G1-H06": (
        "Danos na superfície de uma junta alargada",
        "Seal failure|Falha de vedação",
        "37° flare|Junta alargada de 37°",
        "Scratches on either face|Riscos em qualquer face",
    ),
    "G1-H07": (
        "Posição do anel de vedação na conexão de rosca reta",
        "Seal failure|Falha de vedação",
        "O-ring|Anel de vedação",
        "Cuts and nicks|Cortes e entalhes",
    ),
    "G1-H08": (
        "Formato da anilha e vedação",
        "Flareless joint leak|Vazamento na conexão sem alargamento",
        "Ferrule|Anilha",
        "Distortion|Deformação",
    ),
    "G1-H09": (
        "Danos na gaxeta do flange partido",
        "Split flange leak|Vazamento no flange partido",
        "Packing|Gaxeta",
        "Cuts|Cortes",
    ),
    "G1-D01": (
        "Limites do diagnóstico hidráulico visual",
        "Unexplained malfunction|Falha sem causa aparente",
        "Hydraulics|Sistema hidráulico",
        "Noise and movement|Ruído e movimento",
    ),
    "G1-D02": (
        "Umidade, gotas presas e gotejamento",
        "Leakage|Vazamento",
        "",
        "Whether a drop forms and falls|Formação e queda da gota",
    ),
    "G1-D03": (
        "Travamento mecânico no diagnóstico hidráulico",
        "Binding|Travamento",
        "Mechanism|Mecanismo",
        "Trapped debris|Detritos presos",
    ),
    "G1-D04": (
        "Perda externa de óleo no comando final",
        "External oil loss|Perda externa de óleo",
        "Final drive|Comando final",
        "Drain plug|Bujão de dreno",
    ),
    "G1-D05": (
        "Óleo no respiro traseiro",
        "Oil at rear breather|Óleo no respiro traseiro",
        "Vent line|Linha de respiro",
        "Collected oil|Óleo acumulado",
    ),
    "G1-D06": (
        "Óleo no respiro hidráulico",
        "Oil expelled at hydraulic breather|Óleo expelido pelo respiro hidráulico",
        "Hydraulic reservoir|Reservatório hidráulico",
        "Fluid level|Nível de fluido",
    ),
}


# A node can be shared across cards only for the same observation.
# A relation to a finding does not assert that it caused a failure.
def card_links(sid: str, pt: bool) -> Iterator[tuple[str, str]]:
    _, symptom, component, check = DETAILS[sid]
    for relation, label in (("DESCRIBES", symptom), ("COMPONENT", component), ("CHECK", check)):
        if label:
            yield relation, label.split("|")[pt]
    if sid == "G1-T04":
        yield "DESCRIBES", ("Thrown track", "Saída da esteira")[pt]
