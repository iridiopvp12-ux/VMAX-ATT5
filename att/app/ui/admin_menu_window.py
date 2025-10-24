# att/app/ui/admin_menu_window.py (CORRIGIDO - Debug e import platform)

import FreeSimpleGUI as sg
import os
import subprocess
import platform # <<<--- ADICIONADO IMPORT
from pathlib import Path
from typing import List, Any
import sys

# from app.utils import resource_path # Não usado
from app.config import ConfigLoader
from app.ui.admin_window import AdminWindow

# Para que o AppController possa ser tipado
if "AppController" not in sys.modules:
    try:
        from app.app_controller import AppController
    except ImportError:
        AppController = Any

class AdminMenuWindow:
    """Janela que serve como hub para as funções administrativas."""

    def __init__(self, config: ConfigLoader, username: str):
        self.config = config; self.username = username
        self.window: sg.Window | None = None
        self.font_family = self.config.font_family

    def _get_log_folder_path(self) -> Path:
        """Retorna o caminho para a pasta de logs."""
        # Garante que base_path seja Path
        base_p = Path(self.config.base_path) if isinstance(self.config.base_path, str) else self.config.base_path
        return base_p / 'Logs_Analisador'

    # --- FUNÇÃO SUBSTITUÍDA ---
    def _open_log_folder(self) -> None:
        """Abre a pasta de logs no explorador de arquivos com mais debug."""
        try:
            log_folder = self._get_log_folder_path()
            print(f"[DEBUG] Tentando abrir a pasta de logs em: {log_folder}") # Debug
            log_folder_resolved = log_folder.resolve() # Obtém o caminho absoluto
            print(f"[DEBUG] Caminho absoluto resolvido: {log_folder_resolved}") # Debug

            if not log_folder_resolved.exists() or not log_folder_resolved.is_dir():
                print(f"[DEBUG] Pasta não encontrada ou não é um diretório: {log_folder_resolved}") # Debug
                sg.popup_ok(f"A pasta de logs ainda não existe ou o caminho é inválido.\nCaminho esperado: {log_folder_resolved}", title="Aviso")
                return

            print(f"[DEBUG] Pasta encontrada. Tentando abrir com comando do sistema operacional...") # Debug
            system = platform.system()
            try:
                if system == "Windows":
                    print("[DEBUG] Usando os.startfile para Windows...") # Debug
                    os.startfile(log_folder_resolved)
                elif system == "Darwin": # macOS
                    print("[DEBUG] Usando subprocess.run 'open' para macOS...") # Debug
                    subprocess.run(['open', str(log_folder_resolved)], check=True)
                else: # Linux and other Unix-like
                    print("[DEBUG] Usando subprocess.run 'xdg-open' para Linux/Unix...") # Debug
                    subprocess.run(['xdg-open', str(log_folder_resolved)], check=True)
                print("[DEBUG] Comando para abrir pasta executado.") # Debug
            except FileNotFoundError as fnf_error:
                 print(f"[ERROR] Comando '{fnf_error.filename}' não encontrado no sistema.") # Debug
                 sg.popup_error(f"Não foi possível encontrar o comando para abrir a pasta no seu sistema ('{fnf_error.filename}').\n"
                                f"Por favor, navegue manualmente para:\n{log_folder_resolved}", title="Erro")
            except subprocess.CalledProcessError as cpe_error:
                 print(f"[ERROR] Erro ao executar comando para abrir pasta: {cpe_error}") # Debug
                 sg.popup_error(f"Ocorreu um erro ao tentar abrir a pasta de logs automaticamente.\n"
                                f"Erro: {cpe_error}\n"
                                f"Por favor, navegue manualmente para:\n{log_folder_resolved}", title="Erro")
            except Exception as open_error: # Captura outros erros
                 print(f"[ERROR] Erro inesperado ao tentar abrir a pasta: {open_error}") # Debug
                 sg.popup_error(f"Ocorreu um erro inesperado ao tentar abrir a pasta:\n{open_error}\n"
                                f"Por favor, navegue manualmente para:\n{log_folder_resolved}", title="Erro")

        except Exception as path_error:
            print(f"[ERROR] Erro ao obter ou resolver o caminho da pasta de logs: {path_error}") # Debug
            sg.popup_error(f"Não foi possível determinar o caminho da pasta de logs.\nErro: {path_error}", title="Erro")
    # --- FIM DA FUNÇÃO SUBSTITUÍDA ---


    def _build_layout(self) -> List[List[sg.Element]]:
        """Cria o layout do painel admin."""
        btn_exit = self.config.btn_colors.get('exit', {})
        btn_admin_action = self.config.btn_colors.get('admin', {})
        BG_COLOR = self.config.theme_definition.get('BACKGROUND', '#0F172A')
        TEXT_COLOR = self.config.theme_definition.get('TEXT', '#FAFAFA')

        layout = [
            [sg.Text('Painel Administrativo', font=(self.font_family, 20, 'bold'), justification='center',
                     expand_x=True, pad=((0,0),(15,10)), background_color=BG_COLOR, text_color=TEXT_COLOR)],
            [sg.HorizontalSeparator()],
            [sg.VPush()],
            [sg.Button('Gerenciar Usuários', key='-MANAGE_USERS-', font=(self.font_family, 12), size=(25, 2),
                       button_color=btn_admin_action.get('normal', '#17A2B8'), # Usando cor 'admin'
                       mouseover_colors=btn_admin_action.get('hover', '#1BC5E0'),
                       tooltip='Adicionar/editar/remover usuários do sistema')], # Tooltip atualizado
            [sg.Button('Abrir Pasta de Logs', key='-OPEN_LOGS-', font=(self.font_family, 12), size=(25, 2),
                       button_color=btn_admin_action.get('normal', '#17A2B8'), # Usando cor 'admin'
                       mouseover_colors=btn_admin_action.get('hover', '#1BC5E0'),
                       tooltip='Abrir a pasta onde os logs de execução são salvos')],
            [sg.VPush()],
            [sg.HorizontalSeparator()],
            [sg.Push(background_color=BG_COLOR),
             sg.Button('Voltar', key='-BACK-', font=(self.font_family, 11), size=(15, 1),
                       button_color=btn_exit.get('normal', '#6C757D'),
                       mouseover_colors=btn_exit.get('hover', '#868E96'),
                       tooltip='Voltar para o menu principal')]
        ]
        return layout

    def run(self) -> None:
        """Exibe o painel admin."""
        layout = self._build_layout()
        self.window = sg.Window('Massucatti - Painel Admin', layout, size=(450, 400),
                                finalize=True, modal=True, element_justification='center',
                                icon=self.config.app_icon_path)
        while True:
            event, values = self.window.read()
            if event == sg.WIN_CLOSED or event == '-BACK-': break
            if event == '-MANAGE_USERS-':
                # A permissão 'manage_users' já foi verificada no AppController para chegar aqui
                user_admin_win = AdminWindow(self.config); user_admin_win.run()
            if event == '-OPEN_LOGS-':
                # A permissão 'view_logs' já foi verificada no AppController para chegar aqui
                self._open_log_folder()
        if self.window:
            self.window.close()
        self.window = None