# CCAIP User Manager

## Project Overview
**CCAIP User Manager** is a desktop application developed in Python using **PyQt5**. It is designed to automate and streamline the management of users for a specific service platform (CCAIP). The tool allows for mass processing of user data via Excel files, seamless integration with platform APIs for data synchronization, and flexible exporting of results.

## Key Features
*   **Mass Processing:** Imports user data from Excel (`.xlsx`) files, handling multiple sheets and automatically normalizing column names.
*   **API Integration:** Asynchronously fetches user templates and team data from configured APIs to ensure local data is up-to-date with the platform.
*   **Intelligent Synchronization:**
    *   Distinguishes between new and existing users.
    *   Merges team assignments (preserves existing teams while adding new ones).
    *   Generates unique, sequential 4-digit extensions based on team IDs.
*   **Data Validation:** Automatically handles missing surnames by extracting them from the full name and validates required columns.
*   **Export:** supporting export to both JSON (backup/reuse) and CSV (platform import) formats.

## Architecture
The project follows a modular structure, separating the user interface, business logic, and network operations.

### Directory Structure
*   `main.py`: **Entry Point**. Initializes the `QApplication` and the main window.
*   `app/`: Main application package.
    *   `main_window.py`: Contains `UserEditorApp`, the main controller class. It manages UI state, signals/slots, and coordinates between the UI and the API worker.
    *   `ui_setup.py`: Handles the construction and layout of the graphical user interface widgets.
    *   `api_worker.py`: Implements `ApiWorker` (subclass of `QObject`) to handle blocking network requests (API calls) on a separate thread (`QThread`), preventing UI freezes.
    *   `logic/`: Package for business logic.
        *   `data_processor.py`: Contains pure logic functions (e.g., `processar_dataframe`, `gerar_ramal_unico`) for manipulating Pandas DataFrames and applying business rules.

### Key Technologies
*   **GUI:** PyQt5
*   **Data Manipulation:** Pandas, OpenPyXL
*   **Networking:** Requests (run within QThreads)
*   **Configuration:** python-dotenv

## Setup & Usage

### Prerequisites
*   Python 3.8+
*   `pip`

### Installation
1.  Clone the repository.
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
3.  **Configuration:** Create a `.env` file in the root directory with the following keys:
    ```env
    TEMPLATE_API_URL="<API_URL_FOR_USER_TEMPLATE>"
    TEAMS_API_URL="<API_URL_FOR_TEAMS_LIST>"
    TOKEN="<AUTHORIZATION_TOKEN>"
    ```

### Running the Application
```bash
python main.py
```

## Development Conventions

*   **UI/Logic Separation:** Keep pure Python logic (data processing, validation) in `app/logic/` and separate from UI code in `app/main_window.py`.
*   **Asynchronous Operations:** **NEVER** perform blocking I/O (like `requests.get`) directly in the main UI thread. Always delegate these tasks to `ApiWorker` or a similar threaded mechanism.
*   **Language:** The codebase (variable names, comments, UI strings) is primarily in **Portuguese (PT-BR)**. Maintain this convention for consistency.
*   **Error Handling:** Use `try-except` blocks around external calls (API, File I/O) and provide user feedback via `QMessageBox` or the status bar.
