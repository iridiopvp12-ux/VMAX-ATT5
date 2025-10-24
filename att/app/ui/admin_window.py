# att/app/ui/admin_window.py (CORRIGIDO - Removido placeholder de update)

import FreeSimpleGUI as sg
from typing import Dict, Any, List
from app.config import ConfigLoader
from app.auth import AuthManager, AVAILABLE_PERMISSIONS # Importa as permissões
# from app.utils import resource_path # Não utilizado neste arquivo

class AdminWindow:
    """Interface para gerenciar usuários, utilizando o AuthManager."""

    def __init__(self, config: ConfigLoader):
        self.config = config
        self.auth_manager = AuthManager(self.config.db_path, self.config.admin_user, self.config.salt)
        self.window: sg.Window | None = None
        self.selected_user: str | None = None

    def _save_user_changes(self, values: Dict[str, Any]) -> None:
        """Coleta dados da UI e usa o AuthManager para salvar as alterações."""
        username = self.selected_user if self.selected_user else values['-NEW_USER-'].strip()
        password = values['-NEW_PASS-']
        confirm_password = values['-CONFIRM_PASS-']

        if not username:
            sg.popup_error("Nome de usuário é obrigatório.", title="Erro")
            return

        permissions = []
        for perm_key in AVAILABLE_PERMISSIONS.keys():
            if values.get(f'-PERM_{perm_key}-', False):
                permissions.append(perm_key)

        if self.selected_user:
            # Editando usuário existente
            try:
                self.auth_manager.update_user(
                    username=self.selected_user,
                    new_password=password if password else None,
                    permissions=permissions
                )
                sg.popup_ok(f"Usuário '{self.selected_user}' atualizado.", title="Sucesso")
            except ValueError as e:
                sg.popup_error(str(e), title="Erro")
        else:
            # Criando novo usuário
            if not password:
                sg.popup_error("Senha é obrigatória para novos usuários.", title="Erro")
                return
            if password != confirm_password:
                sg.popup_error("As senhas não coincidem.", title="Erro")
                return
            try:
                self.auth_manager.add_user(username, password, permissions)
                sg.popup_ok(f"Usuário '{username}' criado com sucesso.", title="Sucesso")
                self._reset_form_to_add_mode()
            except ValueError as e:
                sg.popup_error(str(e), title="Erro")

        if self.window:
             self.window['-USER_LIST-'].update(self.auth_manager.get_all_users())

    def _delete_selected_user(self) -> None:
        """Exclui o usuário atualmente selecionado."""
        if not self.selected_user:
            sg.popup_error("Nenhum usuário selecionado.", title="Erro")
            return

        if sg.popup_yes_no(f"Tem certeza que deseja excluir o usuário '{self.selected_user}'?\nEsta ação não pode ser desfeita.", title="Confirmar Exclusão") == 'Yes':
            try:
                self.auth_manager.delete_user(self.selected_user)
                sg.popup_ok(f"Usuário '{self.selected_user}' excluído.", title="Sucesso")
                self._reset_form_to_add_mode()
                if self.window:
                    self.window['-USER_LIST-'].update(self.auth_manager.get_all_users())
            except ValueError as e:
                sg.popup_error(str(e), title="Erro")

    def _update_form_for_edit(self, username: str) -> None:
        """Preenche o formulário com os dados do usuário selecionado."""
        if not self.window: return

        self.selected_user = username
        user_data = self.auth_manager.get_user_data(username)
        if not user_data: return

        self.window['-NEW_USER-'].update(value=username, disabled=True)
        # --- CORREÇÃO: Removido placeholder das chamadas update ---
        self.window['-NEW_PASS-'].update(value='')
        self.window['-CONFIRM_PASS-'].update(value='')
        # --- FIM DA CORREÇÃO ---
        self.window['-SAVE_BUTTON-'].update(text="Salvar Alterações")
        self.window['-DELETE-'].update(disabled=(username.lower() == self.config.admin_user.lower()))
        self.window['-NEW_USER_BTN-'].update(visible=True)

        user_permissions = user_data.get('permissions', [])
        for perm_key in AVAILABLE_PERMISSIONS.keys():
            perm_checkbox = self.window.find_element(f'-PERM_{perm_key}-', silent_on_error=True)
            if perm_checkbox:
                perm_checkbox.update(value=(perm_key in user_permissions))
                is_admin_and_manage = (username.lower() == self.config.admin_user.lower() and perm_key == 'manage_users')
                perm_checkbox.update(disabled=is_admin_and_manage)

    def _reset_form_to_add_mode(self) -> None:
        """Limpa o formulário para o modo de adição."""
        if not self.window: return

        self.selected_user = None
        self.window['-NEW_USER-'].update(value='', disabled=False)
        # --- CORREÇÃO: Removido placeholder das chamadas update ---
        self.window['-NEW_PASS-'].update(value='')
        self.window['-CONFIRM_PASS-'].update(value='')
        # --- FIM DA CORREÇÃO ---
        self.window['-SAVE_BUTTON-'].update(text="Criar Novo Usuário")
        self.window['-DELETE-'].update(disabled=True)
        self.window['-NEW_USER_BTN-'].update(visible=False)
        for perm_key in AVAILABLE_PERMISSIONS.keys():
             perm_checkbox = self.window.find_element(f'-PERM_{perm_key}-', silent_on_error=True)
             if perm_checkbox:
                perm_checkbox.update(value=False, disabled=False)

    def _build_layout(self) -> List[List[sg.Element]]:
        """Cria o layout da janela de admin."""
        theme = self.config.theme_definition
        btn_colors = self.config.btn_colors
        font = (self.config.font_family, 10)

        user_list_col = [
            [sg.Text("Usuários", font=(self.config.font_family, 12, 'bold'), background_color=theme['BACKGROUND'])],
            [sg.Listbox(values=self.auth_manager.get_all_users(), size=(25, 12), key='-USER_LIST-',
                         enable_events=True, font=font)],
            [sg.Button("Novo Usuário", key='-NEW_USER_BTN-', font=font, visible=False)]
        ]

        perm_layout = []
        for key, description in AVAILABLE_PERMISSIONS.items():
            perm_layout.append([sg.Checkbox(description, key=f'-PERM_{key}-', font=font, background_color=theme['BACKGROUND'])])

        edit_details_col = [
            [sg.Text("Detalhes do Usuário", font=(self.config.font_family, 12, 'bold'), background_color=theme['BACKGROUND'])],
            [sg.Text("Usuário:", size=(12, 1), font=font, background_color=theme['BACKGROUND']), sg.Input(key='-NEW_USER-', font=font)],
            [sg.Text("Nova Senha:", size=(12, 1), font=font, background_color=theme['BACKGROUND']), sg.Input(key='-NEW_PASS-', font=font, password_char='*')], # Placeholder definido aqui
            [sg.Text("Confirmar Senha:", size=(12, 1), font=font, background_color=theme['BACKGROUND']), sg.Input(key='-CONFIRM_PASS-', font=font, password_char='*')], # Placeholder definido aqui
            [sg.HorizontalSeparator(pad=((0,0),(10,10)))],
            [sg.Text("Permissões:", font=(font[0], 11, 'bold'), background_color=theme['BACKGROUND'])], # Usando font[0] para pegar a família
            [sg.Column(perm_layout, background_color=theme['BACKGROUND'])],
            [sg.HorizontalSeparator(pad=((0,0),(10,10)))],
            [
                sg.Button("Salvar Alterações", key='-SAVE_BUTTON-', font=font, button_color=btn_colors.get('main',{}).get('normal','#007ACC')),
                sg.Button("Excluir", key='-DELETE-', font=font, button_color=btn_colors.get('exit',{}).get('normal','#6C757D'), disabled=True)
            ]
        ]

        return [
            [sg.Column(user_list_col, background_color=theme['BACKGROUND']), sg.VerticalSeparator(), sg.Column(edit_details_col, background_color=theme['BACKGROUND'])],
            [sg.HorizontalSeparator()],
            [sg.Push(background_color=theme['BACKGROUND']), sg.Button('Fechar', key='-EXIT-', font=(font[0], 11), button_color=btn_colors.get('exit',{}).get('normal','#6C757D'))] # Usando font[0]
        ]

    def run(self) -> None:
        """Exibe a janela e gerencia seu loop de eventos."""
        self.window = sg.Window("Admin - Gerenciar Usuários", self._build_layout(), finalize=True, modal=True, background_color=self.config.theme_definition.get('BACKGROUND','#1E1E1E'), icon=self.config.app_icon_path)
        self._reset_form_to_add_mode()

        while True:
            event, values = self.window.read()
            if event in (sg.WIN_CLOSED, '-EXIT-'):
                break
            elif event == '-USER_LIST-':
                if values['-USER_LIST-']:
                    self._update_form_for_edit(values['-USER_LIST-'][0])
            elif event == '-NEW_USER_BTN-':
                self._reset_form_to_add_mode()
            elif event == '-SAVE_BUTTON-':
                self._save_user_changes(values)
            elif event == '-DELETE-':
                self._delete_selected_user()

        if self.window:
             self.window.close()
        self.window = None