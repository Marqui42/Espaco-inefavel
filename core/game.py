"""
core/game.py
Classe Game: dona da janela, do loop principal (60 FPS com delta time) e da
gestão dos eventos. O comportamento de cada estado fica no StateManager.

--------------------------------------------------------------------------
DOIS ATALHOS DE RECARGA, COM PROPÓSITOS DIFERENTES
--------------------------------------------------------------------------
F4 / CTRL+R ............... RECARGA AO VIVO. Relê settings, balance e as cenas
                            do tutorial e reaplica, SEM reiniciar o processo e
                            SEM perder a posição do personagem. É o atalho de
                            calibragem de hitbox.

SHIFT+F4 / CTRL+SHIFT+R ... REINÍCIO TOTAL. Substitui o processo, como se o
                            jogo tivesse sido fechado e aberto. Necessário
                            quando a mudança é em CÓDIGO DE CLASSE (Player,
                            Camera, Enemy), em arquivo novo ou em nome de
                            constante renomeada.

POR QUE A DIVISÃO EXISTE
Recarregar um módulo atualiza constantes e funções de dados com segurança. Mas
as CLASSES dos módulos recarregados passam a ser objetos novos, enquanto as
instâncias já criadas continuam apontando para as antigas: o isinstance quebra
e o jogo erra em silêncio. Por isso a recarga ao vivo só toca módulos de DADOS
(a lista está em utils/live_reload.py).

REGRA DE OURO: SE O RELANÇAMENTO FALHAR, O JOGO NÃO FECHA. Uma falha de
caminho ou permissão vira uma faixa vermelha no rodapé, e o jogo continua
rodando com o código anterior.

--------------------------------------------------------------------------
ESCALA: UM ÚNICO CAMINHO, EM SOFTWARE
--------------------------------------------------------------------------
O jogo desenha num canvas lógico de settings.WINDOW_SIZE. Quem amplia é
utils/viewport.py. Nenhum modo usa pygame.SCALED: a flag troca o modo de vídeo
do SDL e não aceita ser ligada, desligada e religada no mesmo processo.

--------------------------------------------------------------------------
TELA CHEIA BORDERLESS — E POR QUE NÃO pygame.FULLSCREEN
--------------------------------------------------------------------------
pygame.FULLSCREEN pede uma janela em modo EXCLUSIVO, que o sistema MINIMIZA
quando perde o foco — o sintoma de quem usa dois monitores.

A solução é uma janela SEM MOLDURA, do tamanho do monitor, em (0,0). Parece
tela cheia e continua visível ao perder o foco, porque é uma janela comum.
Quatro peças fazem isso funcionar:
1. pygame.NOFRAME no set_mode;
2. tamanho = resolução do desktop (pygame.display.Info());
3. SDL_VIDEO_WINDOW_POS = "0,0" ANTES do set_mode;
4. SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS = "0", posta na importação deste módulo.

CUSTO: janela borderless não tem botão X. A saída é o F11, que devolve a janela
com moldura.

--------------------------------------------------------------------------
MOUSE
--------------------------------------------------------------------------
Todo consumo de mouse passa por viewport.mouse_position(), que devolve
coordenadas LÓGICAS.

--------------------------------------------------------------------------
REGRAS DE FECHAMENTO (tratadas AQUI, não nos estados)
--------------------------------------------------------------------------
- O botão X / Alt+F4 (pygame.QUIT) fecha o jogo imediatamente, em qualquer
  estado, SEM caixa de confirmação.
- A flag StateManager.should_quit (o "Sim" da caixa de confirmação no MENU)
  também encerra o loop.
"""

import os

import pygame

from config import settings
from core.state_manager import StateManager
from utils import hot_reload
from utils import viewport


# Dica do SDL: não minimizar quando a janela perde o foco. Precisa estar posta
# antes da criação da janela, por isso fica no nível do módulo.
os.environ.setdefault("SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS", "0")

_WINDOWED_FLAG = hot_reload.WINDOWED_FLAG
_WINDOW_SIZE_FLAG = hot_reload.WINDOW_SIZE_FLAG

# Duração das mensagens na tela, em segundos.
_NOTICE_SECONDS = 2.5
_NOTICE_ERROR_SECONDS = 8.0


class Game:
    """Orquestra o Pygame, o loop principal e a máquina de estados."""

    def __init__(self):
        pygame.init()

        self.fullscreen = self._initial_fullscreen()
        self._windowed_size = self._initial_windowed_size()

        self.screen = None
        self.canvas = None

        self._apply_display_mode()

        self.clock = pygame.time.Clock()
        self.running = False

        self._notice_text = ""
        self._notice_left = 0.0
        self._notice_color = settings.WHITE

        self.state_manager = StateManager(self)

    # ------------------------------------------------------------------
    # Estado inicial (herdado do processo anterior, se houver)
    # ------------------------------------------------------------------
    def _initial_fullscreen(self):
        """Tela cheia, salvo se o processo anterior estava em janela."""
        fullscreen = bool(settings.WINDOW_START_FULLSCREEN)

        flag = os.environ.pop(_WINDOWED_FLAG, "")
        if flag == "1":
            fullscreen = False
        elif flag == "0":
            fullscreen = True

        return fullscreen

    def _initial_windowed_size(self):
        """Tamanho de janela do processo anterior, ou o padrão de settings."""
        default = tuple(settings.WINDOW_SIZE)

        raw = os.environ.pop(_WINDOW_SIZE_FLAG, "")
        if not raw:
            return default

        try:
            width_text, height_text = raw.lower().split("x", 1)
            width = int(width_text)
            height = int(height_text)
        except (ValueError, AttributeError):
            return default

        if width <= 0 or height <= 0:
            return default

        return (width, height)

    # ------------------------------------------------------------------
    # Janela
    # ------------------------------------------------------------------
    def _desktop_size(self):
        """Resolução do monitor, para a janela borderless ocupar tudo."""
        try:
            info = pygame.display.Info()
            if info.current_w > 0 and info.current_h > 0:
                return (int(info.current_w), int(info.current_h))
        except pygame.error:
            pass
        return tuple(settings.WINDOW_SIZE)

    def _create_canvas(self):
        """Cria o canvas lógico no formato de pixel da tela.

        O convert() acelera os blits e só existe depois do set_mode.
        """
        self.canvas = pygame.Surface(settings.WINDOW_SIZE).convert()

    def _apply_display_mode(self):
        """(Re)cria a janela no modo atual e reajusta o viewport."""
        pygame.display.set_caption(settings.WINDOW_TITLE)

        viewport.enable_sdl_scaling(False)

        if self.fullscreen:
            desktop = self._desktop_size()
            # Posição ANTES do set_mode: é nesta hora que o SDL lê a dica.
            os.environ["SDL_VIDEO_WINDOW_POS"] = "0,0"
            self.screen = pygame.display.set_mode(desktop, pygame.NOFRAME)
        else:
            # Sem a dica, a janela do F11 nasceria no canto em vez de aparecer
            # centralizada pelo sistema.
            os.environ.pop("SDL_VIDEO_WINDOW_POS", None)
            flags = pygame.RESIZABLE if settings.WINDOW_RESIZABLE else 0
            self.screen = pygame.display.set_mode(self._windowed_size, flags)

        if self.screen is None:
            self.screen = pygame.display.get_surface()

        self._create_canvas()
        viewport.set_window_size(self.screen.get_size())

    def _toggle_fullscreen(self):
        """Alterna tela cheia e janela, preservando o tamanho escolhido.

        SAIR da tela cheia: a janela reaparece em `_windowed_size`. O tamanho do
        monitor NÃO é guardado como tamanho de janela — em borderless ele é a
        resolução do monitor e não serve para isso.

        O try/except existe para o jogo NUNCA fechar por causa de um driver que
        recuse o modo: se o set_mode falhar, volta ao modo anterior.
        """
        previous = self.fullscreen

        if previous:
            self.fullscreen = False
        else:
            if self.screen is not None:
                width, height = self.screen.get_size()
                self._windowed_size = (max(320, int(width)), max(180, int(height)))
            self.fullscreen = True

        try:
            self._apply_display_mode()
        except pygame.error:
            self.fullscreen = previous
            self._apply_display_mode()

    def _refresh_surface(self):
        """Relê a superfície do display, para acompanhar redimensionamento."""
        surface = pygame.display.get_surface()
        if surface is not None and surface is not self.screen:
            self.screen = surface

    # ------------------------------------------------------------------
    # Aviso na tela
    # ------------------------------------------------------------------
    def _show_notice(self, text, seconds=_NOTICE_SECONDS, color=None):
        """Mostra uma mensagem temporária no rodapé do canvas."""
        self._notice_text = str(text)
        self._notice_left = float(seconds)
        self._notice_color = color or settings.WHITE

    def _draw_notice(self, surface):
        """Desenha o aviso, se houver. Sempre no canvas, sem zoom."""
        if self._notice_left <= 0.0 or not self._notice_text:
            return

        font = pygame.font.Font(None, settings.FONT_SMALL_SIZE)

        max_width = settings.WINDOW_WIDTH - 80
        lines = []
        current = ""
        for word in self._notice_text.split(" "):
            candidate = word if not current else f"{current} {word}"
            if font.size(candidate)[0] <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)

        line_height = font.get_linesize()
        padding = 14
        height = len(lines) * line_height + padding * 2
        width = max_width + padding * 2

        panel = pygame.Rect(0, 0, width, height)
        panel.midbottom = (settings.WINDOW_WIDTH // 2, settings.WINDOW_HEIGHT - 24)

        overlay = pygame.Surface(panel.size, pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 215))
        surface.blit(overlay, panel)

        pygame.draw.rect(
            surface, self._notice_color, panel, width=2,
            border_radius=settings.UI_BOX_RADIUS,
        )

        y = panel.top + padding
        for line in lines:
            image = font.render(line, True, self._notice_color)
            surface.blit(image, (panel.left + padding, y))
            y += line_height

    # ------------------------------------------------------------------
    # Recarga ao vivo (F4 / CTRL+R)
    # ------------------------------------------------------------------
    def _live_reload(self):
        """Recarrega os módulos de dados SEM reiniciar o processo.

        O StateManager delega ao estado atual, que pode ter dado próprio para
        reconstruir (o tutorial reconstrói as cenas e mantém o personagem onde
        está).

        Falha aqui é ERRO DE SINTAXE ou de execução no módulo editado: o resto
        continua funcionando com a versão anterior, e a faixa diz qual arquivo
        reclamou.
        """
        reloaded, failures = self.state_manager.live_reload()

        if failures:
            parts = [f"{name}: {error}" for name, error in failures]
            self._show_notice(
                "Recarga com erro — " + " | ".join(parts),
                seconds=_NOTICE_ERROR_SECONDS,
                color=settings.RED,
            )
            return

        if not reloaded:
            self._show_notice(
                "Nada para recarregar: os módulos de dados ainda não foram lidos.",
                seconds=_NOTICE_SECONDS,
                color=settings.YELLOW,
            )
            return

        names = ", ".join(name.split(".")[-1] for name in reloaded)
        self._show_notice(
            f"Recarregado ao vivo: {names}",
            seconds=_NOTICE_SECONDS,
            color=settings.GREEN,
        )

    # ------------------------------------------------------------------
    # Reinício total (SHIFT+F4 / CTRL+SHIFT+R)
    # ------------------------------------------------------------------
    def _restart_game(self):
        """Lança uma instância nova do jogo e, se conseguir, encerra esta.

        A ordem é deliberada:
        1. grava o estado da janela nas variáveis de ambiente;
        2. tenta lançar o processo novo;
        3. SE FALHOU: mostra o motivo e CONTINUA RODANDO;
        4. SE DEU CERTO: espera o filho criar a janela e só então fecha o
           pygame.
        """
        os.environ[_WINDOWED_FLAG] = "0" if self.fullscreen else "1"

        width, height = self.screen.get_size()
        os.environ[_WINDOW_SIZE_FLAG] = f"{int(width)}x{int(height)}"

        ok, reason = hot_reload.restart_process()

        if not ok:
            self._show_notice(
                f"Não foi possível reiniciar o jogo. {reason}",
                seconds=_NOTICE_ERROR_SECONDS,
                color=settings.RED,
            )
            return

        pygame.time.delay(150)
        pygame.quit()
        self.running = False

    # ------------------------------------------------------------------
    # Atalho
    # ------------------------------------------------------------------
    def _reload_action(self, events):
        """Devolve "live", "restart" ou None conforme a tecla deste frame.

        F4 e CTRL+R fazem a mesma coisa porque são os dois reflexos de quem
        programa. O SHIFT transforma o mesmo atalho em reinício total — assim
        não é preciso memorizar uma terceira tecla, só o modificador que
        significa "mais forte".

        A leitura dos modificadores é por event.mod, que eventos KEYDOWN
        carregam (MOUSEWHEEL não carrega).
        """
        if not getattr(settings, "HOT_RELOAD_ENABLED", True):
            return None

        for event in events:
            if event.type != pygame.KEYDOWN:
                continue

            restart = bool(event.mod & pygame.KMOD_SHIFT)

            if event.key == pygame.K_F4:
                return "restart" if restart else "live"

            if event.key == pygame.K_r and (event.mod & pygame.KMOD_CTRL):
                return "restart" if restart else "live"

        return None

    # ------------------------------------------------------------------
    # Loop
    # ------------------------------------------------------------------
    def run(self):
        """Roda o loop principal até o jogo ser fechado."""
        self.running = True

        while self.running:
            dt = min(
                self.clock.tick(settings.TARGET_FPS) / 1000.0,
                settings.MAX_DT_SECONDS,
            )

            if self._notice_left > 0.0:
                self._notice_left = max(0.0, self._notice_left - dt)

            events = pygame.event.get()

            # Fechamento imediato pelo botão X / Alt+F4, em qualquer estado.
            if any(event.type == pygame.QUIT for event in events):
                self.running = False
                break

            # Recarga, antes de qualquer outro tratamento.
            action = self._reload_action(events)
            if action == "live":
                self._live_reload()
                # O lote é descartado: F4 não deve chegar ao estado.
                continue
            if action == "restart":
                self._restart_game()
                if self.running:
                    continue
                break

            # F11 alterna tela cheia, antes de o StateManager ver o evento.
            if any(
                event.type == pygame.KEYDOWN and event.key == pygame.K_F11
                for event in events
            ):
                self._toggle_fullscreen()
                continue

            self._refresh_surface()
            viewport.set_window_size(self.screen.get_size())

            self.state_manager.handle_events(viewport.translate_events(events))
            self.state_manager.update(dt)

            self.state_manager.draw(self.canvas)
            self._draw_notice(self.canvas)
            viewport.present(self.canvas, self.screen)
            pygame.display.flip()

            if self.state_manager.should_quit:
                self.running = False

        pygame.quit()


def main():
    game = Game()
    game.run()


if __name__ == "__main__":
    main()