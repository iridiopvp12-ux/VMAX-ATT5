# att/app/ui/menu_window.py (CORRIGIDO - NameError: cards_por_linha)

import FreeSimpleGUI as sg
from FreeSimpleGUI import Window, Element, Column, Text, Button
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any
import sys
import traceback

from app.config import ConfigLoader

# Para que o AppController possa ser tipado
if "AppController" not in sys.modules:
    try:
        from app.app_controller import AppController
    except ImportError:
        AppController = Any # Evita erro se for importado por outro módulo

class MenuWindow:
    """Encapsula a criação e o loop de eventos da janela do Menu Principal."""

    def __init__(self, config: ConfigLoader, username: str, permissions: List[str]):
        """Inicializa a janela do menu."""
        self.config = config
        self.username = username
        self.user_permissions = permissions
        self.window: Optional[Window] = None

        # --- Estrutura de Dados para os Cards/Botões ---
        self.card_definitions = [
            {
                'key': '-ANALISADOR-',
                'title': 'Analisador Fiscal',
                'desc': 'Análise fiscal para Comercio',
                'permission': 'run_analysis',
            },
            {
                'key': '-ANALISADOR_INDUSTRIAS-',
                'title': 'Analisador Indústrias',
                'desc': 'Análise fiscal para indústrias',
                'permission': 'run_analysis_industrias',
            },
            {
                'key': '-AUTOMA_LHS-',
                'title': 'Automação Linhares',
                'desc': 'Extração de NFSe',
                'permission': 'run_automation_lhs',
            },
        ]

        # Card de Administração
        self.admin_card_def = {
                'key': '-ADMIN_MENU-',
                'title': 'Administração',
                'desc': 'Gerenciar usuários/logs',
                'permissions': ['manage_users', 'view_logs'],
            }

        # Gera o map e as chaves válidas dinamicamente
        self.ferramentas_map: Dict[str, str] = {card['key']: card['key'] for card in self.card_definitions}
        self.show_admin_card = any(p in self.user_permissions for p in self.admin_card_def['permissions'])
        if self.show_admin_card:
             self.ferramentas_map[self.admin_card_def['key']] = self.admin_card_def['key']
        self.chaves_cards_validas = list(self.ferramentas_map.keys())

    def _create_styled_button(self, card_data: Dict[str, Any]) -> Button:
        """Cria um sg.Button estilizado representando um card."""
        key = card_data['key']
        title = card_data['title']
        desc = card_data['desc']
        font_family = self.config.font_family
        font_card_title = (font_family, 12, 'bold')
        default_card_bg = '#2D3748'
        default_card_text = '#E2E8F0'
        default_card_hover = '#4A5568'
        theme_def = self.config.theme_definition or {}
        btn_colors = self.config.btn_colors or {}
        card_colors = btn_colors.get('card', {})
        card_bg_color = card_colors.get('normal_bg', default_card_bg)
        card_text_color = card_colors.get('text', default_card_text)
        card_hover_bg_color = card_colors.get('hover_bg', default_card_hover)
        card_button_color = (card_text_color, card_bg_color)
        card_mouseover_colors = (card_text_color, card_hover_bg_color)
        button_width_chars = 35
        button_height_lines = 4
        button_text = f"{title}\n{desc}"

        return sg.Button(
            button_text, key=key, size=(button_width_chars, button_height_lines),
            font=font_card_title, button_color=card_button_color,
            mouseover_colors=card_mouseover_colors, border_width=0, pad=(15, 15)
        )

    def _handle_click(self, event: str, controller: 'AppController') -> None: # type: ignore
        """Gerencia o clique nos botões das ferramentas."""
        print(f"Handling event: {event}")
        if event is None: return
        if event in self.ferramentas_map:
            print(f"Button/Card clicked, launching tool: {event}")
            controller._launch_tool(event)
        elif event == '-LOGOUT-':
             print("Logout button event handled in run loop.")

    def _build_layout(self) -> List[List[Element]]:
        """Cria o layout da janela do menu dinamicamente."""
        font_family = self.config.font_family
        font_small = (font_family, 10)
        theme = self.config.theme_definition or {}
        bg_color = theme.get('BACKGROUND', '#1E1E1E')
        text_color = theme.get('TEXT', '#E0E0E0')
        separator_color = theme.get('INPUT', '#4A5568')

        header = [
            [
                sg.Text(f"Bem-vindo, {self.username.capitalize()}!", font=(font_family, 18, 'bold'), background_color=bg_color, text_color=text_color, pad=((10,0), (10,5))),
                sg.Push(background_color=bg_color),
                sg.Button('Logout', key='-LOGOUT-', font=font_small, button_color=self.config.btn_colors.get('exit',{}).get('normal','#6C757D'), mouseover_colors=self.config.btn_colors.get('exit',{}).get('hover','#868E96'), pad=((0,10), (10,5)))
            ],
            [sg.HorizontalSeparator(color=separator_color)]
        ]

        layout_cards = []
        for card_def in self.card_definitions:
            required_permission = card_def.get('permission')
            if not required_permission or required_permission in self.user_permissions:
                layout_cards.append(self._create_styled_button(card_def))

        cards_por_linha = 2 # Quantos cards por linha (definido aqui)
        layout_cards_rows = []
        for i in range(0, len(layout_cards), cards_por_linha):
             linha_atual = layout_cards[i:i + cards_por_linha]
             layout_cards_rows.append([sg.Push(bg_color), *linha_atual, sg.Push(bg_color)])

        layout_principal = [
            [sg.Column(header, expand_x=True, background_color=bg_color)],
            [sg.VPush(background_color=bg_color)],
            [sg.Column(layout_cards_rows, background_color=bg_color, expand_x=True, element_justification='center', pad=((0,0), (20,20)))],
            [sg.VPush(background_color=bg_color)]
        ]

        if self.show_admin_card:
            admin_button = self._create_styled_button(self.admin_card_def)
            layout_admin_section = [
                [sg.HorizontalSeparator(color=separator_color, pad=((0,0),(20,15)))],
                [sg.Text("Painel Administrativo", font=(font_family, 16, 'bold'), background_color=bg_color, text_color=text_color, justification='center', expand_x=True, pad=((0,0), (10,10)))],
                [sg.Push(background_color=bg_color), admin_button, sg.Push(background_color=bg_color)]
            ]
            layout_principal.extend(layout_admin_section)

        layout_principal.extend([[sg.VPush(background_color=bg_color)]])
        return layout_principal

    def run(self, controller: 'AppController') -> bool: # type: ignore
        """Exibe a janela do menu e gerencia seu loop de eventos."""
        layout = self._build_layout()

        theme = self.config.theme_definition or {}
        bg_color = theme.get('BACKGROUND', '#1E1E1E')

        # --- CORREÇÃO: Define cards_por_linha aqui ---
        cards_por_linha = 2 # Defina quantos cards quer por linha (mesmo valor de _build_layout)
        # --- FIM DA CORREÇÃO ---

        # Cálculo de Altura
        num_cards_visiveis = sum(1 for card in self.card_definitions if not card.get('permission') or card.get('permission') in self.user_permissions)
        # Usa a variável definida acima
        num_card_rows = (num_cards_visiveis + cards_por_linha - 1) // cards_por_linha

        base_height = 200
        card_row_height = 180
        admin_height = 250 if self.show_admin_card else 0
        window_height = base_height + (num_card_rows * card_row_height) + admin_height
        window_width = 850
        window_height = max(window_height, 500)

        try:
            self.window = sg.Window('VM Contadores - Hub de Ferramentas', layout, size=(window_width, window_height),
                                    element_justification='center',
                                    finalize=True,
                                    resizable=True,
                                    icon=self.config.app_icon_path,
                                    background_color=bg_color,
                                    )
        except Exception as e:
            sg.popup_error(f"Erro ao criar a janela do menu:\n{e}", title="Erro de Layout")
            print(f"Erro ao criar a janela do menu: {e}")
            traceback.print_exc()
            return False

        wants_to_logout = False
        while True:
            try:
                event, values = self.window.read()
                # print(f"Event received: {event}") # Debug
            except Exception as e:
                 print(f"Erro durante window.read(): {e}")
                 sg.popup_error(f"Ocorreu um erro na interface: {e}", title="Erro")
                 wants_to_logout = False
                 break

            if event == sg.WIN_CLOSED:
                wants_to_logout = False; break
            if event == '-LOGOUT-':
                wants_to_logout = True; break

            # Chama _handle_click para qualquer outro evento que não seja None ou TIMEOUT
            if event is not None and event != sg.TIMEOUT_EVENT:
                self._handle_click(event, controller)

        if self.window:
            self.window.close()
        self.window = None
        return wants_to_logout