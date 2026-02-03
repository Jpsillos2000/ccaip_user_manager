# app/api_worker.py
import requests
from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot
from .api_service import fetch_api_data

class ApiWorker(QObject):
    """Worker que vive em uma thread e executa chamadas de API sob demanda."""
    success = pyqtSignal(list, str)
    error = pyqtSignal(str)

    def __init__(self):
        super().__init__()

    @pyqtSlot(str, str)
    def start_job(self, url_key, data_type):
        """Este slot é chamado para iniciar uma nova chamada de API."""
        try:
            data_list = fetch_api_data(url_key, data_type)
            self.success.emit(data_list, data_type)

        except requests.exceptions.Timeout:
            self.error.emit(f"Erro de Timeout: A API ({url_key}) demorou muito para responder.")
        except requests.exceptions.RequestException as e:
            self.error.emit(f"Erro de rede ou na API ({url_key}): {e}")
        except Exception as e:
            self.error.emit(f"Ocorreu um erro inesperado ({url_key}): {e}")