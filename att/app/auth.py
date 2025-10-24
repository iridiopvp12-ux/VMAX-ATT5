# att/app/auth.py (MODIFICADO - Adicionada permissão Indústrias)

import FreeSimpleGUI as sg
import json
import logging
from pathlib import Path
import bcrypt
from typing import Dict, List, Tuple, Optional, Any

# --- ADIÇÃO: Nova permissão e renomeação para clareza ---
AVAILABLE_PERMISSIONS = {
    'run_analysis': 'Executar Análise Fiscal (Geral)', # Renomeado
    'run_analysis_industrias': 'Executar Análise Fiscal (Indústrias)', # <-- NOVA PERMISSÃO
    'run_automation_lhs': 'Executar Automação Linhares',
    'manage_users': 'Gerenciar Usuários',
    'view_logs': 'Visualizar Logs'
}
# --- FIM DA ADIÇÃO ---

class AuthManager:
    """Gerencia o carregamento, validação, adição, edição e permissões de usuários."""

    def __init__(self, users_file: Path, admin_user: str, salt: str):
        """Inicializa o gerenciador de autenticação."""
        self.users_file = users_file
        self.admin_user = admin_user.lower()
        self.salt = salt # Armazena o SALT (idealmente vindo do config)
        self.users: Dict[str, Dict[str, Any]] = self._load_users()

    def _load_users(self) -> Dict[str, Dict[str, Any]]:
        """Carrega usuários do arquivo JSON, garantindo que o admin sempre exista."""
        users_data = {}
        try:
            if self.users_file.exists() and self.users_file.stat().st_size > 0:
                with open(self.users_file, 'r', encoding='utf-8') as f:
                    loaded_data = json.load(f)

                # Normaliza os dados para o formato {password: "...", permissions: [...]}
                for username, data in loaded_data.items():
                    username_lower = username.lower()
                    if isinstance(data, dict) and "password" in data and "permissions" in data:
                        # Garante que as permissões sejam uma lista
                        if isinstance(data["permissions"], list):
                             users_data[username_lower] = data
                        else:
                             # Se não for lista (formato antigo talvez), define padrão
                             print(f"Aviso: Permissões inválidas para '{username_lower}'. Definindo padrão.")
                             users_data[username_lower] = {"password": data["password"], "permissions": ['run_analysis']}
                    elif isinstance(data, str): # Converte do formato antigo (só senha)
                        print(f"Aviso: Convertendo usuário '{username_lower}' do formato antigo.")
                        users_data[username_lower] = {
                            "password": data,
                            "permissions": ['run_analysis', 'run_automation_lhs'] # Permissão padrão antiga
                        }
                    else:
                        print(f"Aviso: Dados inválidos ignorados para '{username_lower}'.")


            # Garante que o admin exista e tenha TODAS as permissões disponíveis
            admin_data = users_data.get(self.admin_user, {"password": "temp_placeholder"}) # Cria se não existir
            admin_data["permissions"] = list(AVAILABLE_PERMISSIONS.keys()) # Sempre atualiza com todas
            users_data[self.admin_user] = admin_data

        except (json.JSONDecodeError, FileNotFoundError, OSError) as e:
            logging.error(f"Erro ao carregar o arquivo de usuários ({self.users_file}): {e}")
            sg.popup_error(f"Erro ao carregar usuários: {e}\nVerifique o arquivo {self.users_file}", title="Erro Crítico")
            # Cria o admin em memória mesmo se o arquivo falhar, para permitir o primeiro acesso
            users_data = {
                self.admin_user: {
                    "password": "temp_placeholder",
                    "permissions": list(AVAILABLE_PERMISSIONS.keys())
                }
            }
        except Exception as e:
             logging.error(f"Erro inesperado ao carregar usuários: {e}")
             sg.popup_error(f"Erro inesperado ao carregar usuários: {e}", title="Erro Crítico")
             users_data = {} # Retorna vazio em caso de erro grave

        # Verificação final para garantir que o admin está presente
        if self.admin_user not in users_data:
             users_data[self.admin_user] = {
                "password": "temp_placeholder",
                "permissions": list(AVAILABLE_PERMISSIONS.keys())
            }

        return users_data

    def _save_users(self) -> None:
        """Salva o dicionário de usuários no arquivo JSON."""
        try:
            # Garante que a pasta pai exista
            self.users_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.users_file, 'w', encoding='utf-8') as f:
                json.dump(self.users, f, indent=2, ensure_ascii=False) # indent=2 para economizar espaço
            logging.info(f"Banco de dados de usuários salvo em {self.users_file}")
        except IOError as e:
            logging.error(f"Falha ao salvar o banco de dados de usuários ({self.users_file}): {e}")
            sg.popup_error(f"Falha ao salvar usuários: {e}")
        except Exception as e:
             logging.error(f"Erro inesperado ao salvar usuários: {e}")
             sg.popup_error(f"Erro inesperado ao salvar usuários: {e}")

    def _hash_password(self, password: str) -> str:
        """Cria um hash seguro da senha usando o salt da classe."""
        if not self.salt:
             logging.error("Salt de segurança não definido. Usando valor padrão inseguro.")
             # Em produção, isso deveria talvez lançar um erro ou usar um salt padrão mais seguro
             default_salt = "insecure_default_salt"
             salted_password = password + default_salt
        else:
            salted_password = password + self.salt
        hashed = bcrypt.hashpw(salted_password.encode('utf-8'), bcrypt.gensalt())
        return hashed.decode('utf-8')

    def _check_password(self, password: str, hashed_pw: str) -> bool:
        """Verifica a senha digitada contra o hash salvo."""
        if not self.salt:
            logging.error("Salt de segurança não definido para verificação.")
            default_salt = "insecure_default_salt"
            salted_password = password + default_salt
        else:
             salted_password = password + self.salt
        try:
            return bcrypt.checkpw(salted_password.encode('utf-8'), hashed_pw.encode('utf-8'))
        except ValueError: # Tratamento para hash inválido no arquivo
             logging.error(f"Hash inválido encontrado no banco de dados: {hashed_pw[:10]}...")
             return False
        except Exception as e:
             logging.error(f"Erro inesperado ao verificar senha: {e}")
             return False

    def get_all_users(self) -> List[str]:
        """Retorna uma lista com todos os nomes de usuário ordenados."""
        return sorted(list(self.users.keys()))

    def get_user_data(self, username: str) -> Optional[Dict[str, Any]]:
        """Retorna os dados (senha e permissões) de um usuário (case-insensitive)."""
        return self.users.get(username.lower())

    def add_user(self, username: str, password: str, permissions: List[str]):
        """Adiciona um novo usuário."""
        username_lower = username.lower()
        if not username or not password:
            raise ValueError("Nome de usuário e senha são obrigatórios.")
        if username_lower in self.users:
            raise ValueError(f"Usuário '{username}' já existe.")
        # Valida se as permissões fornecidas são válidas
        valid_permissions = [p for p in permissions if p in AVAILABLE_PERMISSIONS]
        if len(valid_permissions) != len(permissions):
             logging.warning("Tentativa de adicionar usuário com permissões inválidas. Apenas permissões válidas foram salvas.")

        hashed_pw = self._hash_password(password)

        self.users[username_lower] = {
            "password": hashed_pw,
            "permissions": sorted(list(set(valid_permissions))) # Garante únicas e válidas
        }
        self._save_users()
        logging.info(f"Usuário '{username_lower}' criado com sucesso com permissões: {valid_permissions}")

    def update_user(self, username: str, new_password: Optional[str], permissions: List[str]):
        """Atualiza a senha (se fornecida) e as permissões de um usuário."""
        username_lower = username.lower()
        if username_lower not in self.users:
            raise ValueError("Usuário não encontrado.")

        # Valida as permissões
        valid_permissions = [p for p in permissions if p in AVAILABLE_PERMISSIONS]
        if len(valid_permissions) != len(permissions):
             logging.warning(f"Tentativa de atualizar usuário '{username_lower}' com permissões inválidas. Apenas permissões válidas foram salvas.")

        if new_password:
            hashed_pw = self._hash_password(new_password)
            self.users[username_lower]["password"] = hashed_pw
            logging.info(f"Senha do usuário '{username_lower}' atualizada.")

        # Garante que o admin sempre tenha todas as permissões
        if username_lower == self.admin_user:
            self.users[username_lower]["permissions"] = list(AVAILABLE_PERMISSIONS.keys())
        else:
            self.users[username_lower]["permissions"] = sorted(list(set(valid_permissions))) # Garante únicas e válidas

        self._save_users()
        logging.info(f"Permissões do usuário '{username_lower}' atualizadas para: {self.users[username_lower]['permissions']}")

    def delete_user(self, username: str):
        """Remove um usuário do banco de dados."""
        username_lower = username.lower()
        if username_lower == self.admin_user:
            logging.warning("Tentativa de excluir o usuário administrador principal.")
            raise ValueError("O administrador principal não pode ser excluído.")

        if username_lower in self.users:
            del self.users[username_lower]
            self._save_users()
            logging.info(f"Usuário '{username_lower}' excluído.")
        else:
             raise ValueError("Usuário não encontrado para exclusão.")


    def authenticate(self, username: str, password: str) -> Tuple[bool, Optional[str], List[str]]:
        """Verifica as credenciais do usuário."""
        username_lower = username.lower()
        user_data = self.users.get(username_lower)

        # Caso especial: Pegar permissões para o menu (não precisa de senha) - Usado internamente?
        # if user_data and password == "GET_PERMISSIONS_ONLY":
        #      return True, username, user_data.get("permissions", [])

        # Caso especial: Primeiro login do admin
        if user_data and username_lower == self.admin_user and user_data.get("password") == "temp_placeholder":
            if password: # Se o admin digitou uma senha
                try:
                    self.update_user(username_lower, password, list(AVAILABLE_PERMISSIONS.keys()))
                    sg.popup_ok("Senha do administrador definida com sucesso!", title="Configuração Inicial")
                    return True, username_lower, self.users[username_lower].get("permissions", [])
                except Exception as e:
                    sg.popup_error(f"Erro ao definir a senha inicial do admin: {e}", title="Erro")
                    return False, None, []
            else:
                sg.popup_error("Como este é o primeiro login do admin, você DEVE definir uma senha.", title="Configuração Inicial")
                return False, None, []

        if user_data:
            hashed_pw_from_db = user_data.get("password")
            if hashed_pw_from_db and self._check_password(password, hashed_pw_from_db):
                permissions = user_data.get("permissions", [])
                logging.info(f"Usuário '{username_lower}' autenticado com sucesso.")
                return True, username_lower, permissions
            else:
                logging.warning(f"Falha na autenticação para o usuário '{username_lower}'. Senha incorreta ou hash inválido.")
        else:
             logging.warning(f"Tentativa de login com usuário inexistente: '{username_lower}'.")


        return False, None, []

    def reload_users(self):
        """Recarrega os usuários do arquivo."""
        logging.info("Recarregando usuários do arquivo...")
        self.users = self._load_users()