"""Corta os personagens e soldados da folha characters_sheet.png em frames 16x16 px.

Uso:
    python tools/cut_sprites.py

Grupos são lidos na ordem de leitura da folha (faixas de 4 células de altura, da
esquerda para a direita). GROUP_ORDER define o nome de cada grupo nessa ordem.
O terminal mostra "grupo detectado N -> entidade" para conferência.

Coordenadas em (coluna, linha), base 1, como na tabela do projeto.
Os índices internos começam em 0: coluna - 1 = índice horizontal, linha - 1 = índice vertical.

Layouts:
    character: personagens do bem (5 colunas x 6 linhas)
        colunas 1-3 = frente, direita dele, esquerda dele
        coluna 4 = de costas (só linhas 1 a 3)
        coluna 5 = sono (só Caleb, linha 1)
        linha 1 = parado (também blink frame 0)
        linhas 2 e 3 = andando (perna direita, perna esquerda)
        linhas 4, 5 e 6 = piscar frames 1, 2 e 3 (colunas 1 a 3)
    standard: soldados e robô (4 colunas x 3 linhas)
        colunas 1-4 = frente, direita dele, esquerda dele, costas
        linha 1 = parado, linhas 2 e 3 = andando
        linha 4 em diante (soldados) vai para _revisao/
    strip: robô vilão, tira de 4 sprites (frente, direita, esquerda, costas)
"""
import os
import re
import sys
from collections import deque
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT", "1")

import pygame  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SPRITES_DIR = PROJECT_ROOT / "assets" / "sprites"
SHEET_PATH = SPRITES_DIR / "characters_sheet.png"
DETECTED_DIR = SPRITES_DIR / "_detectados"
REVIEW_DIR = SPRITES_DIR / "_revisao"

CELL_SIZE = 16
BLACK_THRESHOLD = 12
PREVIEW_SCALE = 2
LABEL_MARGIN = 24

# Ordem dos grupos na folha (leitura: faixas de cima para baixo, esquerda para direita)
# (pasta, nome da entidade, layout, tem sono)
GROUP_ORDER: list[tuple[str, str, str, bool]] = [
    ("player", "caleb", "character", True),
    ("robot", "robo", "standard", False),
    ("enemies", "soldado_ingles_a", "standard", False),
    ("enemies", "soldado_ingles_b", "standard", False),
    ("enemies", "soldado_italiano_a", "standard", False),
    ("enemies", "soldado_italiano_b", "standard", False),
    ("enemies", "soldado_italiano_c", "standard", False),
    ("player", "irina", "character", False),
    ("player", "sofia", "character", False),
    ("enemies", "soldado_alemao_a", "standard", False),
    ("enemies", "soldado_alemao_b", "standard", False),
    ("enemies", "soldado_russo_a", "standard", False),
    ("enemies", "soldado_russo_b", "standard", False),
    ("player", "dr_pj", "character", False),
    ("enemies", "robo_vilao", "strip", False),
    ("enemies", "soldado_frances_a", "standard", False),
    ("enemies", "soldado_frances_b", "standard", False),
    ("player", "eva", "character", False),
]

# Grade esperada em (colunas, linhas), só para aviso no terminal
EXPECTED_DIMS: dict[str, tuple[int, int]] = {
    "character": (5, 6),
    "standard": (4, 3),
    "strip": (8, 3),
}

DIRS3 = {0: "down", 1: "side_right", 2: "side_left"}
DIRS4 = {0: "down", 1: "side_right", 2: "side_left", 3: "up"}

NAME_PATTERN = re.compile(
    r"^[a-z_]+_(idle|walk|blink|sleep)_(down|up|side_left|side_right)_\d+\.png$"
)


def load_with_alpha(path: Path) -> pygame.Surface:
    """Carrega a imagem em superfície com alpha, sem precisar de janela aberta."""
    loaded = pygame.image.load(str(path))
    image = pygame.Surface(loaded.get_size(), pygame.SRCALPHA)
    image.blit(loaded, (0, 0))
    return image


def remove_black_background(surface: pygame.Surface) -> pygame.Surface:
    """Torna transparentes os pixels quase pretos."""
    width, height = surface.get_size()
    for x in range(width):
        for y in range(height):
            r, g, b, _ = surface.get_at((x, y))
            if r < BLACK_THRESHOLD and g < BLACK_THRESHOLD and b < BLACK_THRESHOLD:
                surface.set_at((x, y), (0, 0, 0, 0))
    return surface


def cell_has_content(sheet: pygame.Surface, col: int, row: int) -> bool:
    """Indica se a célula 16x16 tem algum pixel visível."""
    rect = pygame.Rect(col * CELL_SIZE, row * CELL_SIZE, CELL_SIZE, CELL_SIZE)
    return pygame.mask.from_surface(sheet.subsurface(rect)).count() > 0


def cells_with_content(sheet: pygame.Surface, cols: int, rows: int) -> set[tuple[int, int]]:
    """Retorna todas as células 16x16 que têm algum pixel visível."""
    return {
        (col, row)
        for row in range(rows)
        for col in range(cols)
        if cell_has_content(sheet, col, row)
    }


def group_cells(content: set[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """Agrupa células vizinhas (8 direções) em blocos, ordenados na ordem de leitura."""
    seen: set[tuple[int, int]] = set()
    groups = []
    for start in sorted(content, key=lambda p: (p[1], p[0])):
        if start in seen:
            continue
        seen.add(start)
        queue = deque([start])
        cells = []
        while queue:
            col, row = queue.popleft()
            cells.append((col, row))
            for dc in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    neighbour = (col + dc, row + dr)
                    if neighbour in content and neighbour not in seen:
                        seen.add(neighbour)
                        queue.append(neighbour)
        groups.append(cells)
    groups.sort(key=lambda cells: (min(r for _, r in cells) // 4, min(c for c, _ in cells)))
    return groups


def bounding_rect(cells: list[tuple[int, int]]) -> pygame.Rect:
    """Retângulo em pixels que envolve todas as células do grupo."""
    min_col = min(c for c, _ in cells)
    max_col = max(c for c, _ in cells)
    min_row = min(r for _, r in cells)
    max_row = max(r for _, r in cells)
    return pygame.Rect(
        min_col * CELL_SIZE,
        min_row * CELL_SIZE,
        (max_col - min_col + 1) * CELL_SIZE,
        (max_row - min_row + 1) * CELL_SIZE,
    )


def character_names(entity: str, col: int, row: int, has_sleep: bool) -> list[str] | None:
    """Nomes de arquivo da célula (índices 0) no layout de personagem, ou None se for revisão."""
    if row == 0:
        if col in DIRS3:
            return [
                f"{entity}_idle_{DIRS3[col]}_0.png",
                f"{entity}_blink_{DIRS3[col]}_0.png",  # linha 1 também é o frame 0 do piscar
            ]
        if col == 3:
            return [f"{entity}_idle_up_0.png"]
        if col == 4 and has_sleep:
            return [f"{entity}_sleep_down_0.png"]
        return None
    if row in (1, 2):
        frame = row - 1
        if col in DIRS3:
            return [f"{entity}_walk_{DIRS3[col]}_{frame}.png"]
        if col == 3:
            return [f"{entity}_walk_up_{frame}.png"]
        return None
    if row in (3, 4, 5) and col in DIRS3:
        return [f"{entity}_blink_{DIRS3[col]}_{row - 2}.png"]  # linhas 4, 5, 6 = frames 1, 2, 3
    return None


def standard_names(entity: str, col: int, row: int) -> list[str] | None:
    """Nomes de arquivo da célula no layout padrão (4 colunas, parado e andando)."""
    if row == 0 and col in DIRS4:
        return [f"{entity}_idle_{DIRS4[col]}_0.png"]
    if row in (1, 2) and col in DIRS4:
        return [f"{entity}_walk_{DIRS4[col]}_{row - 1}.png"]
    return None


def save_cell(sheet: pygame.Surface, col: int, row: int, path: Path) -> None:
    """Salva uma célula 16x16 como PNG."""
    rect = pygame.Rect(col * CELL_SIZE, row * CELL_SIZE, CELL_SIZE, CELL_SIZE)
    pygame.image.save(sheet.subsurface(rect).copy(), str(path))


def save_strip(sheet: pygame.Surface, rect: pygame.Rect, out_dir: Path, entity: str) -> int:
    """Corta a tira do robô vilão em 4 sprites iguais: frente, direita, esquerda, costas."""
    frames = len(DIRS4)
    if rect.w % frames:
        print(f"  [aviso] largura {rect.w}px não divide em {frames} sprites iguais")
    frame_w = rect.w // frames
    saved = 0
    for index, direction in DIRS4.items():
        part = pygame.Rect(rect.x + index * frame_w, rect.y, frame_w, rect.h)
        filename = f"{entity}_idle_{direction}_0.png"
        if not NAME_PATTERN.match(filename):
            print(f"  [nome inválido] {filename}")
            continue
        pygame.image.save(sheet.subsurface(part).copy(), str(out_dir / filename))
        saved += 1
    return saved


def save_numbered_preview(sheet: pygame.Surface, groups: list, path: Path) -> None:
    """Salva a folha ampliada com a caixa e o número de cada grupo detectado."""
    pygame.font.init()
    font = pygame.font.Font(None, 20)
    width, height = sheet.get_size()
    preview = pygame.Surface(
        (LABEL_MARGIN + width * PREVIEW_SCALE, LABEL_MARGIN + height * PREVIEW_SCALE)
    )
    preview.fill((40, 40, 48))
    preview.blit(
        pygame.transform.scale(sheet, (width * PREVIEW_SCALE, height * PREVIEW_SCALE)),
        (LABEL_MARGIN, LABEL_MARGIN),
    )
    for number, cells in enumerate(groups, start=1):
        rect = bounding_rect(cells)
        box = pygame.Rect(
            LABEL_MARGIN + rect.x * PREVIEW_SCALE,
            LABEL_MARGIN + rect.y * PREVIEW_SCALE,
            rect.w * PREVIEW_SCALE,
            rect.h * PREVIEW_SCALE,
        )
        pygame.draw.rect(preview, (255, 220, 0), box, 2)
        preview.blit(font.render(str(number), True, (255, 80, 80)), (box.x + 2, box.y + 2))
    pygame.image.save(preview, str(path))


def main() -> None:
    if not SHEET_PATH.is_file():
        sys.exit(f"Folha não encontrada: {SHEET_PATH}")

    sheet = remove_black_background(load_with_alpha(SHEET_PATH))
    width, height = sheet.get_size()
    if width % CELL_SIZE or height % CELL_SIZE:
        sys.exit(f"Tamanho {width}x{height} não é múltiplo de {CELL_SIZE} px")

    sheet_cols, sheet_rows = width // CELL_SIZE, height // CELL_SIZE
    groups = group_cells(cells_with_content(sheet, sheet_cols, sheet_rows))
    print(f"Folha {width}x{height}: {len(groups)} grupos detectados, {len(GROUP_ORDER)} esperados")
    if len(groups) != len(GROUP_ORDER):
        print("[divergência] a contagem de grupos não bate. Confira o preview_numerado.png antes de usar os arquivos.")

    DETECTED_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    save_numbered_preview(sheet, groups, DETECTED_DIR / "preview_numerado.png")

    total_saved = 0
    total_review = 0

    for index, (folder, entity, layout, has_sleep) in enumerate(GROUP_ORDER, start=1):
        if index > len(groups):
            print(f"[faltando] grupo {index} ({entity}) não foi detectado")
            continue

        cells = groups[index - 1]
        rect = bounding_rect(cells)
        origin_col = rect.x // CELL_SIZE
        origin_row = rect.y // CELL_SIZE
        found_cols = rect.w // CELL_SIZE
        found_rows = rect.h // CELL_SIZE
        out_dir = SPRITES_DIR / folder
        out_dir.mkdir(parents=True, exist_ok=True)

        print(f"grupo detectado {index:02d} -> {entity} ({layout}): {found_cols}x{found_rows} células")
        if layout in EXPECTED_DIMS:
            exp_cols, exp_rows = EXPECTED_DIMS[layout]
            if (found_cols, found_rows) != (exp_cols, exp_rows):
                print(f"  [divergência] esperado {exp_cols}x{exp_rows} colunas x linhas")

        if layout == "strip":
            saved = save_strip(sheet, rect, out_dir, entity)
            total_saved += saved
            print(f"  tira de 4 sprites: {saved} salvos")
            continue

        saved_here = 0
        review_here = 0
        for local_row in range(found_rows):
            for local_col in range(found_cols):
                col = origin_col + local_col
                row = origin_row + local_row
                if not cell_has_content(sheet, col, row):
                    continue

                if layout == "character":
                    names = character_names(entity, local_col, local_row, has_sleep)
                else:
                    names = standard_names(entity, local_col, local_row)

                if names is None:
                    review_name = f"g{index:02d}_{entity}_l{local_row + 1}_c{local_col + 1}.png"
                    save_cell(sheet, col, row, REVIEW_DIR / review_name)
                    review_here += 1
                    continue

                for filename in names:
                    if not NAME_PATTERN.match(filename):
                        print(f"  [nome inválido] {filename}")
                        continue
                    save_cell(sheet, col, row, out_dir / filename)
                    saved_here += 1

        total_saved += saved_here
        total_review += review_here
        print(f"  {saved_here} arquivos salvos, {review_here} células para revisão")

    print(f"Arquivos salvos: {total_saved}")
    print(f"Células para revisão em {REVIEW_DIR}: {total_review}")


if __name__ == "__main__":
    main()