"""
systems/collision.py
Colisão sólida do Espaço Inefável.

Até aqui o jogo só tinha colisão de COMBATE: projétil x hitbox, inimigo x
jogador, inimigo x torre. Nada impedia o jogador de caminhar para dentro da
esfera — e como a esfera é desenhada DEPOIS do jogador, o sprite dela cobria o
personagem, dando o efeito de "atravessar por baixo".

A resolução é por EMPURRÃO (push-out), não por bloqueio de movimento: a
entidade se move e, se terminar dentro de um obstáculo, a posição é
reposicionada na borda. Vantagens:
- funciona com dash e com qualquer velocidade, sem depender do delta time;
- desliza pela borda em vez de parar de repente;
- não exige alterar o movimento de nenhuma entidade.

TRÊS OBJETOS SÓLIDOS, cada um com geometria própria:
1. ESFERA (Máquina do Tempo) — o corpo flutua, então o jogador passa por trás
   dele. Só a BASE é sólida, em três formas de duas famílias:
     - ELIPSE (a tigela): SPHERE_BASE_SIZE / SPHERE_BASE_OFFSET_Y;
     - TRAPÉZIO (boca da base): SPHERE_TRAP_SIZE / SPHERE_TRAP_OFFSET_Y;
     - ELIPSE DO PÉ: SPHERE_FOOT_ELLIPSE_SIZE / SPHERE_FOOT_OFFSET_Y.
   O pé era um trapézio até a v5. Virou elipse porque o afunilamento em V
   criava uma aresta reta no contorno: quem encostava pela diagonal escorregava
   por ela, e a área sólida não acompanhava a sapata redonda da arte. Duas
   medidas em vez de três, e nenhuma aresta.
2. BANCADA DE ENGENHARIA — dois trapézios, independentes do SPRITE. A arte
   desce via BENCH_SPRITE_OFFSET_Y (em entities/bench.py), mas a colisão tem
   deslocamento próprio:
     - TRAPÉZIO 1: BENCH_TRAP_SIZE / BENCH_TRAP_OFFSET_Y;
     - TRAPÉZIO 2: BENCH_TRAP2_SIZE / BENCH_TRAP2_OFFSET_Y.
3. PLATAFORMA DO ROBÔ — uma ELIPSE no pé da plataforma, independente das duas
   camadas de arte (base e topo):
     - ELIPSE: ROBOT_PLATFORM_COLLIDE_SIZE / _OFFSET_Y.

A plataforma usa ELIPSE, e não círculo, porque a base é mais larga que alta —
mesmo raciocínio da tigela da esfera. Um círculo obrigaria a escolher entre
uma colisão larga demais nas laterais ou curta demais no fundo.

DUAS FORMAS DE RESOLVER:
- push_out(): empurrão puro, usado pelo JOGADOR. Devolve a posição para a
  borda e pronto. É o comportamento correto para quem é controlado pelo mouse:
  escapar sozinho do obstáculo tiraria o controle do jogador.
- resolve_slide(): empurrão com DESVIO OBRIGATÓRIO, usado só pelo ROBÔ. Recusa
  a repulsão a 90° (aquela que anula o passo e trava a entidade insistente) e
  acrescenta sempre uma componente lateral. Explicação completa na seção
  "RESOLUÇÃO COM DESVIO OBRIGATÓRIO", mais abaixo.

QUEM COLIDE COM O QUÊ — a distinção é o ponto central deste módulo:
  JOGADOR  x  esfera .................. SÓLIDO
  JOGADOR  x  bancada ................. SÓLIDO
  JOGADOR  x  plataforma do Robô ...... SÓLIDO
  ROBÔ     x  esfera .................. SÓLIDO
  ROBÔ     x  bancada ................. SÓLIDO
  ROBÔ     x  plataforma do Robô ...... IGNORADO (ver abaixo)

Por que o ROBÔ atravessa a plataforma: ela é a CASA dele — o ponto para onde
ele sempre volta quando não há drops no mapa. Se a plataforma fosse sólida
para ele, o próprio ponto de retorno seria inalcançável: ele seria repelido
da elipse justamente ao tentar chegar em casa, e ficaria orbitando a borda
dela para sempre. A plataforma é o chão onde ele pisa, não um obstáculo.
Isso está codificado em robot_collision_shapes(), que devolve só a esfera e a
bancada.

OS DOIS CONJUNTOS SÃO A FONTE ÚNICA
robot_collision_shapes() e player_collision_shapes() descrevem as formas de
cada entidade. Quem chama (state_manager e robot) deve usar essas funções em
vez de montar as listas à mão: foi assim que a troca do pé de trapézio para
elipse exigiu mudar dois lugares. Com as funções, muda-se um.

Separar arte de colisão é intencional: dá para apoiar o sprite no chão e
depois encaixar a área sólida no pé dele, sem que um arraste o outro.

O trapézio é resolvido como POLÍGONO CONVEXO genérico: a função serve para
qualquer quadrilátero e é reaproveitável.

Tudo em coordenadas de MUNDO. As medidas vêm de config/settings.py e
config/balance.py.

DIAGNÓSTICO: draw_solid_areas() desenha as áreas sólidas na tela, para
calibrar no olho com F1 ligado. O corpo do Robô NÃO é desenhado — o raio dele
é interno e só aparece no comportamento, não no diagnóstico.
"""

import math

import pygame

from config import settings


# Margem para considerar dois pontos iguais, em px. Abaixo disso a diferença é
# ruído de ponto flutuante, não deslocamento real.
_EPSILON = 0.001

# Quantas vezes tentar recolocar o desvio lateral antes de aceitar o resultado
# bruto. Em curvas fechadas um único empurrão lateral pode cair dentro da
# própria forma; a repetição resolve, e o frame seguinte fecha o resto.
_DEFLECTION_ITERATIONS = 3


# ---------------------------------------------------------------------------
# Geometria de apoio
# ---------------------------------------------------------------------------
def _closest_point_on_segment(px, py, x1, y1, x2, y2):
    """Ponto do segmento (x1,y1)-(x2,y2) mais próximo de (px,py)."""
    ex = x2 - x1
    ey = y2 - y1
    length_sq = ex * ex + ey * ey
    if length_sq <= 0:
        return (float(x1), float(y1))
    t = ((px - x1) * ex + (py - y1) * ey) / length_sq
    t = max(0.0, min(1.0, t))
    return (x1 + ex * t, y1 + ey * t)


def _signed_area(vertices):
    """Área assinada do polígono. Positiva em sentido anti-horário."""
    total = 0.0
    count = len(vertices)
    for i in range(count):
        x1, y1 = vertices[i]
        x2, y2 = vertices[(i + 1) % count]
        total += x1 * y2 - x2 * y1
    return total / 2.0


def _point_in_convex_polygon(px, py, vertices):
    """True se o ponto está dentro do polígono convexo (vértices CCW)."""
    count = len(vertices)
    for i in range(count):
        x1, y1 = vertices[i]
        x2, y2 = vertices[(i + 1) % count]
        cross = (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)
        if cross < 0:
            return False
    return True


def _centroid(vertices):
    """Centro médio dos vértices. Bom o bastante para orientar normais."""
    count = len(vertices)
    if count <= 0:
        return (0.0, 0.0)
    return (
        sum(v[0] for v in vertices) / count,
        sum(v[1] for v in vertices) / count,
    )


def _trapezoid_vertices(center_x, center_y, size):
    """Vértices de um trapézio alinhado aos eixos.

    size = (largura do TOPO, largura da BASE, altura).
    O topo pode ser mais estreito que a base (o caso da tigela, que alarga
    para o chão) ou mais largo, porque a resolução do polígono não depende
    disso.

    Ordem: topo-esquerdo, topo-direito, base-direita, base-esquerda.
    """
    top_width, bottom_width, height = size
    half_h = height / 2.0
    top_half = top_width / 2.0
    bottom_half = bottom_width / 2.0
    return [
        (center_x - top_half, center_y - half_h),
        (center_x + top_half, center_y - half_h),
        (center_x + bottom_half, center_y + half_h),
        (center_x - bottom_half, center_y + half_h),
    ]


def _ellipse_shape(center, size):
    """(centro, semi_x, semi_y) a partir de um centro e de (largura, altura).

    Existe para as formas elípticas da esfera e da plataforma compartilharem a
    mesma conversão: o settings guarda LARGURA e ALTURA totais, e push_out
    trabalha com SEMI-eixos. Dividir por dois em um lugar só evita que uma
    das formas fique com o dobro do tamanho por um /2 esquecido.
    """
    semi_x = max(0.0, float(size[0]) / 2.0)
    semi_y = max(0.0, float(size[1]) / 2.0)
    return (float(center[0]), float(center[1])), semi_x, semi_y


def _normalize(x, y):
    """Vetor unitário. Devolve (0, 0) quando o comprimento é nulo."""
    length = math.hypot(x, y)
    if length <= 0:
        return (0.0, 0.0)
    return (x / length, y / length)


def _angle_between(ax, ay, bx, by):
    """Ângulo em radianos (0 a pi) entre dois vetores."""
    length_a = math.hypot(ax, ay)
    length_b = math.hypot(bx, by)
    if length_a <= 0 or length_b <= 0:
        return 0.0
    cosine = (ax * bx + ay * by) / (length_a * length_b)
    return math.acos(max(-1.0, min(1.0, cosine)))


# ---------------------------------------------------------------------------
# Empurrão primitivo: círculo
# ---------------------------------------------------------------------------
def push_out_of_circle(position, radius, center, obstacle_radius):
    """Empurra um círculo para fora de outro. Devolve uma posição nova."""
    dx = position[0] - center[0]
    dy = position[1] - center[1]
    distance = math.hypot(dx, dy)
    reach = radius + obstacle_radius
    if distance >= reach:
        return [float(position[0]), float(position[1])]
    if distance <= 0:
        # Centro exatamente sobre o centro do obstáculo: direção fixa, para
        # não dividir por zero.
        return [float(center[0] + reach), float(center[1])]
    scale = reach / distance
    return [center[0] + dx * scale, center[1] + dy * scale]


# ---------------------------------------------------------------------------
# Empurrão primitivo: elipse
# ---------------------------------------------------------------------------
def push_out_of_ellipse(position, radius, center, semi_x, semi_y):
    """Empurra um círculo para fora de uma ELIPSE alinhada aos eixos.

    Truque do espaço escalado: dividindo o eixo Y por (semi_x / semi_y), a
    elipse vira um círculo de raio semi_x. O empurrão é resolvido nesse espaço
    circular e o Y é convertido de volta. Assim o jogador desliza pela curva
    do oval em vez de travar numa caixa envolvente.

    Aproximação: dentro do espaço escalado o jogador também seria uma elipse;
    tratá-lo como círculo de raio `radius` é levemente mais generoso na
    vertical. Para uma base achatada, a diferença é de poucos pixels e não
    aparece no jogo.
    """
    if semi_x <= 0 or semi_y <= 0:
        return [float(position[0]), float(position[1])]

    stretch = semi_x / semi_y
    dx = position[0] - center[0]
    dy = (position[1] - center[1]) * stretch
    distance = math.hypot(dx, dy)
    reach = semi_x + radius

    if distance >= reach:
        return [float(position[0]), float(position[1])]

    if distance <= 0:
        # Centro exatamente sobre o centro do oval: sai para a direita.
        return [float(center[0] + reach), float(center[1])]

    scale = reach / distance
    return [
        center[0] + dx * scale,
        center[1] + (dy * scale) / stretch,
    ]


# ---------------------------------------------------------------------------
# Empurrão primitivo: polígono convexo (serve para os trapézios)
# ---------------------------------------------------------------------------
def push_out_of_convex_polygon(position, radius, vertices):
    """Empurra um círculo para fora de um polígono CONVEXO.

    Resolve pelas arestas: encontra o ponto da borda mais próximo do centro e
    empurra ao longo da normal daquela aresta. Se o centro estiver ENTRANDO no
    polígono (caso de dash), sai pela normal externa da aresta mais próxima —
    o que evita o personagem ficar preso quando atravessa de uma vez.

    Aceita os vértices em qualquer ordem; a orientação é normalizada.
    """
    if len(vertices) < 3:
        return [float(position[0]), float(position[1])]

    poly = list(vertices)
    if _signed_area(poly) < 0:
        poly.reverse()

    px, py = position[0], position[1]
    inside = _point_in_convex_polygon(px, py, poly)
    centroid = _centroid(poly)

    best_point = None
    best_distance = None
    best_normal = None

    count = len(poly)
    for i in range(count):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % count]

        closest = _closest_point_on_segment(px, py, x1, y1, x2, y2)
        distance = math.hypot(closest[0] - px, closest[1] - py)

        if best_distance is None or distance < best_distance:
            ex = x2 - x1
            ey = y2 - y1
            edge_length = math.hypot(ex, ey)
            if edge_length <= 0:
                normal = (1.0, 0.0)
            else:
                normal = (ey / edge_length, -ex / edge_length)
                # Garante que a normal aponta para FORA do polígono.
                mid_x = (x1 + x2) / 2.0
                mid_y = (y1 + y2) / 2.0
                if (
                    (mid_x - centroid[0]) * normal[0]
                    + (mid_y - centroid[1]) * normal[1]
                    < 0
                ):
                    normal = (-normal[0], -normal[1])
            best_point = closest
            best_distance = distance
            best_normal = normal

    if best_point is None or best_normal is None:
        return [float(px), float(py)]

    # Centro dentro do polígono: sai pela normal externa da aresta mais perto.
    if inside:
        return [
            best_point[0] + best_normal[0] * radius,
            best_point[1] + best_normal[1] * radius,
        ]

    if best_distance >= radius:
        return [float(px), float(py)]

    if best_distance <= 0:
        return [
            best_point[0] + best_normal[0] * radius,
            best_point[1] + best_normal[1] * radius,
        ]

    dx = (px - best_point[0]) / best_distance
    dy = (py - best_point[1]) / best_distance
    shift = radius - best_distance
    return [px + dx * shift, py + dy * shift]


# ---------------------------------------------------------------------------
# Empurrão primitivo: retângulo
# ---------------------------------------------------------------------------
def push_out_of_rect(position, radius, rect):
    """Empurra um círculo para fora de um retângulo alinhado aos eixos.

    Sai sempre pela face mais próxima, o que produz o deslizamento natural
    pela borda em vez de travar o movimento.
    """
    x, y = position[0], position[1]
    inside = rect.left <= x <= rect.right and rect.top <= y <= rect.bottom

    if inside:
        # Centro dentro do retângulo: sai pela face mais próxima.
        gaps = (
            (x - rect.left, "left"),
            (rect.right - x, "right"),
            (y - rect.top, "top"),
            (rect.bottom - y, "bottom"),
        )
        _, side = min(gaps)
        if side == "left":
            return [float(rect.left - radius), float(y)]
        if side == "right":
            return [float(rect.right + radius), float(y)]
        if side == "top":
            return [float(x), float(rect.top - radius)]
        return [float(x), float(rect.bottom + radius)]

    # Centro fora: usa o ponto mais próximo da borda.
    nearest_x = min(max(x, rect.left), rect.right)
    nearest_y = min(max(y, rect.top), rect.bottom)
    dx = x - nearest_x
    dy = y - nearest_y
    distance = math.hypot(dx, dy)

    if distance >= radius:
        return [float(x), float(y)]

    if distance <= 0:
        # Centro sobre a borda, sem normal definida: empurra para cima.
        return [float(x), float(rect.top - radius)]

    scale = radius / distance
    return [nearest_x + dx * scale, nearest_y + dy * scale]


# ---------------------------------------------------------------------------
# Empurrão combinado
# ---------------------------------------------------------------------------
def push_out(
    position,
    radius,
    circles=(),
    ellipses=(),
    polygons=(),
    rects=(),
):
    """Aplica todos os obstáculos em sequência. Devolve a posição final.

    A ordem importa quando dois obstáculos se sobrepõem: o último empurrão
    vence. Como cada empurrão resolve a sobreposição por completo, aplicar
    formas em sequência não gera oscilação — a seguinte só age se o resultado
    anterior ainda estiver dentro dela.

    circles:  sequência de tuplas (center, obstacle_radius)
    ellipses: sequência de tuplas (center, semi_x, semi_y)
    polygons: sequência de listas de vértices (x, y)
    rects:    sequência de pygame.Rect
    """
    result = [float(position[0]), float(position[1])]

    for center, obstacle_radius in circles:
        result = push_out_of_circle(result, radius, center, obstacle_radius)

    for center, semi_x, semi_y in ellipses:
        result = push_out_of_ellipse(result, radius, center, semi_x, semi_y)

    for vertices in polygons:
        result = push_out_of_convex_polygon(result, radius, vertices)

    for rect in rects:
        result = push_out_of_rect(result, radius, rect)

    return result


# ---------------------------------------------------------------------------
# RESOLUÇÃO COM DESVIO OBRIGATÓRIO (exclusiva do ROBÔ)
# ---------------------------------------------------------------------------
# O push-out puro devolve a entidade exatamente para a borda do obstáculo. Se
# ela insistir em andar de frente, o ciclo vira:
#
#     anda  ->  entra no obstáculo  ->  é empurrada de volta ao mesmo ponto
#     ->  anda de novo  ->  entra de novo  ->  ...
#
# Deslocamento líquido zero. A entidade fica PRESA. É o "empurrão a 90°": a
# repulsão sai perfeitamente oposta ao movimento e cancela o passo a cada
# frame.
#
# Aqui esse empurrão reto é RECUSADO. Mede-se o ângulo entre a repulsão e o
# OPOSTO da direção de marcha:
#
#     0°      ->  repulsão exatamente para trás  => travamento
#     >= 30°  ->  a repulsão já sai em diagonal  => o deslizamento acontece só
#
# Quando o ângulo fica abaixo do mínimo, a posição final recebe uma componente
# LATERAL — sempre para a direita ou para a esquerda — e o Robô escorrega pela
# borda em vez de bater de frente. Nunca existe resolução a 90°.
#
# O lado do desvio é escolhido pelo que mais aproxima do destino, e é mantido
# por alguns frames para o Robô não ficar trocando de lado no meio do contorno.
#
# SÓ O ROBÔ USA ESTA FUNÇÃO. O jogador continua no push_out puro: ele é
# controlado pelo mouse e escapar sozinho do obstáculo tiraria o controle dele.
def _pick_lateral_sign(origin, tangent_x, tangent_y, move_dir, destination):
    """Escolhe o lado do desvio: +1 ou -1.

    Prioriza o lado que mais aproxima do destino. Quando o destino está
    exatamente na linha da normal (Robô empurrando a parede de frente para o
    alvo), a projeção na tangente é nula e a escolha cai no sentido do
    movimento — o lado de onde ele veio, para não atravessar o obstáculo.
    """
    if destination is not None:
        to_target_x = destination[0] - origin[0]
        to_target_y = destination[1] - origin[1]
        projection = tangent_x * to_target_x + tangent_y * to_target_y
        if abs(projection) > _EPSILON:
            return 1.0 if projection > 0 else -1.0

    cross = move_dir[0] * tangent_y - move_dir[1] * tangent_x
    return 1.0 if cross >= 0 else -1.0


def resolve_slide(
    position,
    radius,
    shapes,
    move_dir,
    step,
    destination=None,
    lateral_sign=0,
    min_deflection_degrees=None,
):
    """Empurra para fora SEM nunca devolver por um ângulo de 90°.

    position      = posição já movida neste frame (pode estar dentro da forma)
    radius        = raio do corpo que colide
    shapes        = dicionário pronto para push_out (ver robot_collision_shapes)
    move_dir      = direção unitária da marcha deste frame
    step          = distância percorrida neste frame (base do desvio lateral)
    destination   = alvo da marcha; usado só para escolher o lado do desvio
    lateral_sign  = +1 / -1 para manter o lado já escolhido; 0 deixa escolher
    min_deflection_degrees = sobrescreve settings quando informado

    Devolve (nova_posicao, encostou, lateral_sign):
      nova_posicao = posição final, já empurrada para fora e desviada
      encostou     = True quando houve sobreposição resolvida
      lateral_sign = o lado usado (para o chamador lembrar nos próximos frames)
    """
    resolved = push_out(position, radius, **shapes)
    correction_x = resolved[0] - position[0]
    correction_y = resolved[1] - position[1]

    if math.hypot(correction_x, correction_y) <= _EPSILON:
        # Nenhuma sobreposição: nada a resolver.
        return resolved, False, lateral_sign

    if min_deflection_degrees is None:
        min_deflection_degrees = getattr(
            settings, "ROBOT_DEFLECTION_MIN_DEGREES", 30.0
        )
    minimum = math.radians(max(0.0, min(90.0, min_deflection_degrees)))

    # Ângulo entre a repulsão e o oposto da direção de marcha.
    # 0 = repulsão reta para trás (travamento); pi = repulsão para frente.
    angle = _angle_between(
        correction_x, correction_y, -move_dir[0], -move_dir[1]
    )

    if angle >= minimum:
        # Já sai em diagonal: a repulsão sozinha resolve o deslizamento.
        return resolved, True, lateral_sign

    # Repulsão praticamente reta: recusa o 90° e acrescenta o desvio lateral.
    normal_x, normal_y = _normalize(correction_x, correction_y)
    tangent_x, tangent_y = -normal_y, normal_x

    sign = lateral_sign
    if sign == 0:
        sign = _pick_lateral_sign(
            resolved, tangent_x, tangent_y, move_dir, destination
        )

    # Base do desvio: proporcional ao passo do frame, com piso para passos
    # minúsculos ainda produzirem escorregamento perceptível.
    base = max(abs(step), 0.5)
    lateral = base * math.sin(minimum)

    candidate = [resolved[0], resolved[1]]
    moved_away = False

    for _ in range(_DEFLECTION_ITERATIONS):
        probe = [
            candidate[0] + tangent_x * sign * lateral,
            candidate[1] + tangent_y * sign * lateral,
        ]
        fixed = push_out(probe, radius, **shapes)
        candidate = fixed
        # Só conta como desvio se a posição final realmente saiu da borda onde
        # ela estava travando.
        if math.hypot(fixed[0] - resolved[0], fixed[1] - resolved[1]) > _EPSILON:
            moved_away = True
            break

    if not moved_away:
        # Todas as tentativas foram absorvidas pelo obstáculo (canto fechado).
        # Aceita o desvio bruto: uma sobreposição residual de poucos pixels é
        # corrigida no frame seguinte, e é o que impede o Robô de travar.
        candidate = [
            resolved[0] + tangent_x * sign * lateral,
            resolved[1] + tangent_y * sign * lateral,
        ]

    return candidate, True, sign


# ---------------------------------------------------------------------------
# ESFERA (Máquina do Tempo) — formas sólidas
# ---------------------------------------------------------------------------
def sphere_base_ellipse():
    """(centro, semi_x, semi_y) da base oval da esfera (a tigela).

    A largura acompanha a ponta a ponta da tigela; a altura é a espessura do
    pedestal. O centro fica deslocado para baixo em relação ao centro do
    sprite, porque o corpo da esfera flutua e a base encosta no chão.
    """
    center = (
        settings.TIME_MACHINE_POS[0],
        settings.TIME_MACHINE_POS[1] + settings.SPHERE_BASE_OFFSET_Y,
    )
    return _ellipse_shape(center, settings.SPHERE_BASE_SIZE)


def sphere_trapezoid_polygon():
    """Vértices do TRAPÉZIO da esfera — a boca da base."""
    return _trapezoid_vertices(
        settings.TIME_MACHINE_POS[0],
        settings.TIME_MACHINE_POS[1] + settings.SPHERE_TRAP_OFFSET_Y,
        settings.SPHERE_TRAP_SIZE,
    )


def sphere_foot_ellipse():
    """(centro, semi_x, semi_y) da ELIPSE do pé da esfera.

    Substitui o antigo trapézio do pé. Era formalmente `sphere_trapezoid2_...`
    e o nome mudou porque a forma mudou: elipse tem dois eixos, trapézio tem
    três medidas, e chamar de trapézio uma elipse só confundiria quem for
    calibrar no futuro.

    A elipse é mais ESTREITA que a tigela (ver settings) de propósito: a
    sapata fica dentro do perfil da base, e o jogador é empurrado quando a arte
    já está visivelmente ali.
    """
    center = (
        settings.TIME_MACHINE_POS[0],
        settings.TIME_MACHINE_POS[1] + settings.SPHERE_FOOT_OFFSET_Y,
    )
    return _ellipse_shape(center, settings.SPHERE_FOOT_ELLIPSE_SIZE)


def sphere_base_rect():
    """Retângulo envolvente da base oval — usado só no desenho de debug."""
    center, semi_x, semi_y = sphere_base_ellipse()
    rect = pygame.Rect(0, 0, int(semi_x * 2), int(semi_y * 2))
    rect.center = (int(center[0]), int(center[1]))
    return rect


# ---------------------------------------------------------------------------
# BANCADA DE ENGENHARIA — formas sólidas
# ---------------------------------------------------------------------------
def bench_trapezoid_polygon():
    """Vértices do TRAPÉZIO 1 da bancada (parte de cima do pé)."""
    return _trapezoid_vertices(
        settings.BENCH_ENGINE_POS[0],
        settings.BENCH_ENGINE_POS[1] + settings.BENCH_TRAP_OFFSET_Y,
        settings.BENCH_TRAP_SIZE,
    )


def bench_trapezoid2_polygon():
    """Vértices do TRAPÉZIO 2 da bancada (parte de baixo do pé)."""
    return _trapezoid_vertices(
        settings.BENCH_ENGINE_POS[0],
        settings.BENCH_ENGINE_POS[1] + settings.BENCH_TRAP2_OFFSET_Y,
        settings.BENCH_TRAP2_SIZE,
    )


def bench_footprint_rect():
    """Retângulo do SPRITE da bancada — referência visual no debug.

    NÃO é usado na colisão: a área sólida são os dois trapézios. Serve para
    você ver, com F1, onde a arte está em relação à área que o jogador não
    atravessa.
    """
    offset_y = getattr(settings, "BENCH_SPRITE_OFFSET_Y", 0)
    rect = pygame.Rect(0, 0, *settings.BENCH_SIZE)
    rect.center = (
        settings.BENCH_ENGINE_POS[0],
        settings.BENCH_ENGINE_POS[1] + offset_y,
    )
    return rect


# ---------------------------------------------------------------------------
# PLATAFORMA DO ROBÔ — forma sólida
# ---------------------------------------------------------------------------
def robot_platform_ellipse():
    """(centro, semi_x, semi_y) da ELIPSE sólida da plataforma do Robô.

    Independente das duas camadas de arte (base e topo): mover o sprite não
    move a colisão. O centro parte de ROBOT_POS, a casa do Robô.

    Elipse achatada porque a base é mais larga que alta.
    ROBOT_PLATFORM_COLLIDE_SIZE = (largura, altura): a altura vira o semi-eixo
    Y, então metade dela fica acima do centro e metade abaixo.

    ATENÇÃO: usada SÓ pelo jogador. O Robô ignora esta forma — ver
    robot_collision_shapes().
    """
    center = (
        settings.ROBOT_POS[0],
        settings.ROBOT_POS[1]
        + getattr(settings, "ROBOT_PLATFORM_COLLIDE_OFFSET_Y", 0),
    )
    return _ellipse_shape(
        center, getattr(settings, "ROBOT_PLATFORM_COLLIDE_SIZE", (0, 0))
    )


# ---------------------------------------------------------------------------
# Conjuntos de obstáculos por entidade
# ---------------------------------------------------------------------------
def robot_collision_shapes():
    """Formas sólidas que o ROBÔ precisa evitar.

    Devolve um dicionário pronto para **push_out / resolve_slide.

    ENTRA:  esfera (elipse da tigela + trapézio da boca + ELIPSE DO PÉ) e
            bancada (2 trapézios).
    FICA FORA, DE PROPÓSITO: a plataforma do Robô.

    A plataforma é a casa dele — o ponto para onde ele sempre volta quando não
    há drops no mapa. Se ela fosse sólida para ele, o próprio ponto de retorno
    seria inalcançável: ele seria repelido da elipse exatamente ao chegar em
    casa e ficaria orbitando a borda dela para sempre. A plataforma é o chão
    onde ele pisa, não um obstáculo.

    Consequência prática: o Robô atravessa a plataforma sem nenhum desvio,
    mas continua contornando a esfera e a bancada com desvio lateral.
    """
    return {
        "ellipses": [
            sphere_base_ellipse(),
            sphere_foot_ellipse(),
        ],
        "polygons": [
            sphere_trapezoid_polygon(),
            bench_trapezoid_polygon(),
            bench_trapezoid2_polygon(),
        ],
    }


def player_collision_shapes():
    """Formas sólidas que o JOGADOR precisa evitar.

    Inclui tudo o que o Robô evita MAIS a plataforma do Robô — o jogador não
    sobe nela.

    ESTA FUNÇÃO É A FONTE ÚNICA DO JOGADOR. O PlayingState chama
    `push_out(posicao, raio, **player_collision_shapes())` em vez de montar as
    listas à mão: foi montando à mão que o antigo trapézio do pé exigia edição
    em dois arquivos ao mesmo tempo.
    """
    shapes = robot_collision_shapes()
    shapes["ellipses"] = list(shapes["ellipses"]) + [robot_platform_ellipse()]
    return shapes


# ---------------------------------------------------------------------------
# Debug
# ---------------------------------------------------------------------------
def draw_solid_areas(surface, camera, color, width=2):
    """Desenha as áreas sólidas na tela, para calibrar com F1.

    Mostra: elipse da tigela, trapézio da boca e ELIPSE DO PÉ da esfera; dois
    trapézios da bancada; a elipse da plataforma do Robô; e o contorno do
    SPRITE da bancada.

    O corpo do Robô NÃO é desenhado: ROBOT_COLLIDE_RADIUS é um valor interno,
    usado só no cálculo de repulsão. Desenhá-lo sobre a plataforma poluía a
    leitura do diagnóstico e não correspondia a nenhuma área sólida real.

    Todas as formas são alinhadas aos eixos, então basta transladar os pontos.
    """
    # --- Esfera: tigela (elipse) ---
    center, semi_x, semi_y = sphere_base_ellipse()
    pos = camera.apply(center)
    rect = pygame.Rect(
        int(pos[0] - semi_x), int(pos[1] - semi_y),
        int(semi_x * 2), int(semi_y * 2),
    )
    pygame.draw.ellipse(surface, color, rect, width)

    # --- Esfera: boca da base (trapézio) ---
    points = [camera.apply(point) for point in sphere_trapezoid_polygon()]
    pygame.draw.polygon(surface, color, points, width)

    # --- Esfera: pé (elipse) ---
    foot_center, foot_semi_x, foot_semi_y = sphere_foot_ellipse()
    pos = camera.apply(foot_center)
    rect = pygame.Rect(
        int(pos[0] - foot_semi_x), int(pos[1] - foot_semi_y),
        max(1, int(foot_semi_x * 2)), max(1, int(foot_semi_y * 2)),
    )
    pygame.draw.ellipse(surface, color, rect, width)

    # --- Bancada ---
    points = [camera.apply(point) for point in bench_trapezoid_polygon()]
    pygame.draw.polygon(surface, color, points, width)
    points = [camera.apply(point) for point in bench_trapezoid2_polygon()]
    pygame.draw.polygon(surface, color, points, width)

    # Contorno do sprite, em traço mais fino e cor própria: mostra a arte
    # contra a colisão. Não é área sólida.
    footprint = bench_footprint_rect()
    pos = camera.apply((footprint.left, footprint.top))
    pygame.draw.rect(
        surface,
        settings.CYAN,
        pygame.Rect(pos[0], pos[1], footprint.width, footprint.height),
        1,
    )

    # --- Plataforma do Robô (elipse) ---
    platform_center, platform_semi_x, platform_semi_y = robot_platform_ellipse()
    pos = camera.apply(platform_center)
    rect = pygame.Rect(
        int(pos[0] - platform_semi_x),
        int(pos[1] - platform_semi_y),
        max(1, int(platform_semi_x * 2)),
        max(1, int(platform_semi_y * 2)),
    )
    pygame.draw.ellipse(surface, color, rect, width)