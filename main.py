import os
import json
from datetime import datetime
from pathlib import Path
import sys
import traceback
import re
from difflib import SequenceMatcher

try:
    from colorama import init, Fore, Style
    init(autoreset=True)
except ImportError:
    print("Install 'colorama': pip install colorama")
    sys.exit()

try:
    from send2trash import send2trash
except ImportError:
    print("Install 'send2trash': pip install send2trash")
    sys.exit()

# === GLOBAL VARIABLES ===
LANG = {}
SETTINGS = {}
MODS_PATH = ""

def load_json(filepath):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None

def save_json(filepath, data):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def init():
    global LANG, SETTINGS, MODS_PATH

    SETTINGS = load_json("settings.json")
    if not SETTINGS:
        print("Error: settings.json not found!")
        sys.exit()

    MODS_PATH = SETTINGS.get("mods_path", "./Mods")

    lang_file = SETTINGS.get("language", "en.json")
    lang_data = load_json(lang_file)
    if not lang_data:
        print(LANG.get("invalid_language_file", "Invalid or corrupted language file."))
        sys.exit()
    LANG = lang_data

    resource_path = os.path.join(MODS_PATH, "Resource.cfg")
    if not os.path.exists(resource_path):
        print(LANG["resource_cfg_missing"])

def change_language():
    lang_file = input(LANG["choose_language"] + " ")
    data = load_json(lang_file)
    if data:
        SETTINGS["language"] = lang_file
        save_json("settings.json", SETTINGS)
        print(LANG["language_changed"])
        return data
    else:
        print(LANG["invalid_language_file"])
        return None

def relative_path(full_path):
    rel = os.path.relpath(full_path, MODS_PATH)
    return os.path.join("Mods", rel)

def print_file_info(name, folder, date_str=None):
    folder_colored = Fore.BLUE + folder + Style.RESET_ALL
    name_colored = Fore.GREEN + name + Style.RESET_ALL
    if date_str:
        date_colored = Fore.BLUE + date_str + Style.RESET_ALL
        print(f"{name_colored} --> {folder_colored} | {date_colored}")
    else:
        print(f"{name_colored} --> {folder_colored}")

def find_and_manage_files():
    query = input(LANG.get("input_search_query", "Input search query (supports regex): "))
    try:
        pattern = re.compile(query, re.IGNORECASE)
    except re.error:
        print(LANG.get("invalid_regex", "Invalid regular expression."))
        return

    ignored_dirs = set(SETTINGS.get("ignored_directories", []))
    ignored_files = set(SETTINGS.get("ignored_files", []))

    matched_files = []

    for root, dirs, files in os.walk(MODS_PATH, topdown=True):
        dirs[:] = [d for d in dirs if d not in ignored_dirs]

        for file in files:
            if file in ignored_files:
                continue
            if pattern.search(file):
                full_path = os.path.join(root, file)
                rel_path = relative_path(full_path)
                folder = os.path.dirname(rel_path)
                matched_files.append((file, folder, full_path))

    if not matched_files:
        print(LANG.get("no_matches_found", "No matches found."))
        return

    print(LANG.get("matches_found", "Matches found:"))
    for i, (file, folder, full_path) in enumerate(matched_files, 1):
        print(f"{i}. {Fore.GREEN}{file}{Style.RESET_ALL} ---> {Fore.BLUE}{folder}{Style.RESET_ALL}")

    print("\n1. " + LANG.get("move_files_to_dir", "Move files to directory"))
    print("2. " + LANG.get("delete_files_to_trash", "Move files to trash"))
    action_choice = input(LANG.get("choose_action", "Choose action (1 or 2): "))

    if action_choice == "1":
        dest_dir = input(LANG.get("input_destination_dir", "Input destination directory path: ")).strip()
        dest_path = os.path.join(MODS_PATH, dest_dir)
        os.makedirs(dest_path, exist_ok=True)
        for file, folder, full_path in matched_files:
            new_path = os.path.join(dest_path, file)
            if os.path.exists(new_path):
                print(f"{LANG["path_conflict"]} {new_path}")
                continue
            os.rename(full_path, new_path)
            print(f"{LANG["new_path"]} {full_path} → {new_path}")
    elif action_choice == "2":
        for file, folder, full_path in matched_files:
            send2trash(full_path)
            print(f"{LANG["trashed"]} {full_path}")
    else:
        print(LANG.get("unknown_command", "Unknown command."))

# Nested mods
def list_by_ext():
    mode = SETTINGS.get("search_mode", "both")
    allowed = []
    if mode == "both":
        allowed = [".ts4script", ".package"]
    elif mode == "ts4script":
        allowed = [".ts4script"]
    elif mode == "package":
        allowed = [".package"]

    ignored_dirs = set(SETTINGS.get("ignored_directories", []))

    index = 1
    for root, dirs, files in os.walk(MODS_PATH, topdown=True):
        dirs[:] = [d for d in dirs if d not in ignored_dirs]
        level = root[len(MODS_PATH):].count(os.sep)
        if level <= 1:  # Skip zero and first levels of nesting
            continue

        for file in files:
            if Path(file).suffix.lower() in allowed:
                full_path = os.path.join(root, file)
                rel_path = relative_path(full_path)
                folder = os.path.dirname(rel_path)
                date_str = datetime.fromtimestamp(os.path.getmtime(full_path)).strftime('%Y-%m-%d %H:%M:%S')

                print(f"{index}. ", end="")
                print_file_info(file, folder, date_str)
                index += 1

    if index == 1:
        print(LANG["no_files_found"])

def show_duplicates():
    print(LANG["found_duplicates"])
    seen = {}
    ignored_dirs = set(SETTINGS.get("ignored_directories", []))
    allowed = [".ts4script", ".package"]

    for root, dirs, files in os.walk(MODS_PATH, topdown=True):
        dirs[:] = [d for d in dirs if d not in ignored_dirs]

        for file in files:
            if Path(file).suffix.lower() in allowed:
                name = file.lower()
                path = os.path.join(root, file)
                rel_path = relative_path(path)
                folder = os.path.dirname(rel_path)

                if name in seen:
                    existing = seen[name]
                    print(f"{Fore.RED}{existing['name']}{Style.RESET_ALL} ---> {Fore.CYAN}{existing['folder']}{Style.RESET_ALL} | "
                          f"{Fore.RED}{file}{Style.RESET_ALL} ---> {Fore.CYAN}{folder}{Style.RESET_ALL}")
                else:
                    seen[name] = {"name": file, "folder": folder}

def show_invalid():
    print(LANG["invalid_files_list"])
    allowed_exts = set(SETTINGS.get("allowed_extensions", []))
    ignored_dirs = set(SETTINGS.get("ignored_directories", []))
    ignored_files = set(SETTINGS.get("ignored_files", []))

    invalid_files = []

    for root, dirs, files in os.walk(MODS_PATH, topdown=True):
        dirs[:] = [d for d in dirs if d not in ignored_dirs]

        for file in files:
            if file in ignored_files:
                continue
            ext = Path(file).suffix.lower()
            if ext not in allowed_exts:
                full_path = os.path.join(root, file)
                rel_path = relative_path(full_path)
                folder = os.path.dirname(rel_path)
                invalid_files.append((file, folder, full_path))

    if not invalid_files:
        print(LANG["no_files_found"])
        return

    for i, (file, folder, full_path) in enumerate(invalid_files, 1):
        file_colored = Fore.RED + file + Style.RESET_ALL
        folder_colored = Fore.CYAN + folder + Style.RESET_ALL
        print(f"{i}. {file_colored} ---> {folder_colored}")

    action = input(LANG["delete_all_invalid"] + " (y/n): ")
    if action.lower() == "y":
        for file, folder, full_path in invalid_files:
            try:
                # Normalize the path to handle any path separator issues
                normalized_path = os.path.normpath(full_path)
                
                # Check if the file actually exists
                if not os.path.exists(normalized_path):
                    print(f"{LANG["trash_fail_notfound"]} {normalized_path}")
                    continue
                
                send2trash(normalized_path)
                print(f"{LANG["trashed"]} {normalized_path}")
            except Exception as e:
                print(f"{LANG["trash_fail_other"]} {full_path}, {LANG["trash_fail_reason"]} {e}")
                print(f"{LANG["trash_fail_preserved"]} {full_path}")
                
def list_by_date(filter_date_str=None):
    ignored_dirs = set(SETTINGS.get("ignored_directories", []))
    ignored_files = set(SETTINGS.get("ignored_files", []))
    allowed_date_exts = set(SETTINGS.get("allowed_date_formats", []))

    files_with_time = []

    for root, dirs, files in os.walk(MODS_PATH, topdown=True):
        dirs[:] = [d for d in dirs if d not in ignored_dirs]

        for file in files:
            if file in ignored_files:
                continue
            ext = Path(file).suffix.lower()
            if ext in allowed_date_exts:
                path = os.path.join(root, file)
                mtime = os.path.getmtime(path)
                dt = datetime.fromtimestamp(mtime)
                if filter_date_str:
                    filter_date = datetime.strptime(filter_date_str, "%Y-%m-%d")
                    if dt.date() > filter_date.date():
                        continue
                rel_path = relative_path(path)
                folder = os.path.dirname(rel_path)
                files_with_time.append((dt, file, folder))

    files_with_time.sort(key=lambda x: x[0])

    for i, (dt, file, folder) in enumerate(files_with_time, 1):
        date_str = dt.strftime('%Y-%m-%d %H:%M:%S')
        print(f"{i}. ", end="")
        print_file_info(file, folder, date_str)

def edit_settings_menu():
    while True:
        print("\n" + LANG["edit_settings_prompt"])
        print("1. " + LANG["setting_path_mods"])
        print("2. " + LANG["setting_allowed_extensions"])
        print("3. " + LANG["setting_allowed_date_formats"])
        print("4. " + LANG["setting_ignored_dirs"])
        print("5. " + LANG["setting_ignored_files"])
        print("6. " + LANG["setting_search_mode"])
        print("7. " + LANG["setting_include_query_in_similarity"])
        print("8. ← " + LANG["main_menu"])
        choice = input(LANG["choose_command"])

        if choice == "1":
            new_path = input(f"({LANG['current']} {SETTINGS['mods_path']}): ").strip()
            if new_path:
                SETTINGS["mods_path"] = new_path
        elif choice == "2":
            allowed_input = input(f"({LANG['current']} {','.join(SETTINGS['allowed_extensions'])}): ").strip()
            if allowed_input:
                SETTINGS["allowed_extensions"] = [ext.strip() for ext in allowed_input.split(",")]
        elif choice == "3":
            allowed_date_input = input(f"({LANG['current']} {','.join(SETTINGS['allowed_date_formats'])}): ").strip()
            if allowed_date_input:
                SETTINGS["allowed_date_formats"] = [ext.strip() for ext in allowed_date_input.split(",")]
        elif choice == "4":
            ignored_dirs_input = input(f"({LANG['current']} {','.join(SETTINGS['ignored_directories'])}): ").strip()
            if ignored_dirs_input:
                SETTINGS["ignored_directories"] = [d.strip() for d in ignored_dirs_input.split(",")]
        elif choice == "5":
            ignored_files_input = input(f"({LANG['current']} {','.join(SETTINGS['ignored_files'])}): ").strip()
            if ignored_files_input:
                SETTINGS["ignored_files"] = [f.strip() for f in ignored_files_input.split(",")]
        elif choice == "6":
            search_mode_input = input(f"({LANG['current']} {SETTINGS['search_mode']}): ").strip()
            if search_mode_input in ["both", "ts4script", "package"]:
                SETTINGS["search_mode"] = search_mode_input
        elif choice == "7":
            include = input(f"({LANG['current']} {'Yes' if SETTINGS['include_query_in_similarity'] else 'No'}): ").strip().lower()
            if include in ['yes', 'true', '1', 'y']:
                SETTINGS["include_query_in_similarity"] = True
            elif include in ['no', 'false', '0', 'n']:
                SETTINGS["include_query_in_similarity"] = False
        elif choice == "8":
            break
        else:
            print(LANG["unknown_command"])

    save_json("settings.json", SETTINGS)
    print(LANG["settings_saved"])
    
def find_similar_files():
    query = input(LANG.get("input_search_query_similarity", "Input search query: ")).lower()
    if not query:
        print(LANG.get("empty_query", "Query cannot be empty."))
        return

    print("1. " + LANG.get("match_ratio_percent", "Match ratio in percentage"))
    print("2. " + LANG.get("match_count_chars", "Match count in characters"))
    calc_type = input(LANG.get("choose_calc_type", "Choose calculation type (1 or 2): "))

    threshold = None
    if calc_type == "1":
        try:
            threshold = float(input(LANG.get("input_percentage_threshold", "Input percentage threshold (0-100): ")))
            if not 0 <= threshold <= 100:
                raise ValueError
        except ValueError:
            print(LANG.get("invalid_threshold", "Invalid threshold value."))
            return
    elif calc_type == "2":
        try:
            threshold = int(input(LANG.get("input_char_count_threshold", "Input character count threshold: ")))
            if threshold < 0:
                raise ValueError
        except ValueError:
            print(LANG.get("invalid_threshold", "Invalid threshold value."))
            return
    else:
        print(LANG.get("unknown_command", "Unknown command."))
        return

    include_query_in_calc = SETTINGS.get("include_query_in_similarity", False)

    ignored_dirs = set(SETTINGS.get("ignored_directories", []))
    ignored_files = set(SETTINGS.get("ignored_files", []))

    matched_files = []

    for root, dirs, files in os.walk(MODS_PATH, topdown=True):
        dirs[:] = [d for d in dirs if d not in ignored_dirs]

        for file in files:
            if file in ignored_files:
                continue

            filename = os.path.splitext(file)[0].lower()
            if include_query_in_calc:
                similarity = SequenceMatcher(None, query, filename).ratio()
                score = similarity * max(len(query), len(filename)) if calc_type == "2" else similarity * 100
            else:
                similarity = SequenceMatcher(None, query, filename).quick_ratio()
                score = similarity * max(len(query), len(filename)) if calc_type == "2" else similarity * 100

            if (calc_type == "1" and score >= threshold) or (calc_type == "2" and score >= threshold):
                full_path = os.path.join(root, file)
                rel_path = relative_path(full_path)
                folder = os.path.dirname(rel_path)
                matched_files.append((file, folder, score))

    if not matched_files:
        print(LANG.get("no_matches_found", "No matches found."))
        return

    print(LANG.get("matches_found", "Matches found:"))
    for i, (file, folder, score) in enumerate(sorted(matched_files, key=lambda x: x[2], reverse=True), 1):
        score_display = f"{score:.2f}" if calc_type == "1" else str(int(score))
        print(f"{i}. {Fore.GREEN}{file}{Style.RESET_ALL} ---> {Fore.BLUE}{folder}{Style.RESET_ALL} ({score_display})")

# Перенаправляем stderr в файл log.txt
class LogFileHandler:
    def __init__(self, filename='log.txt'):
        self.logfile = open(filename, 'a', encoding='utf-8')
        self.original_stderr = sys.stderr

    def write(self, message):
        self.logfile.write(message)
        self.logfile.flush()
        self.original_stderr.write(message)

    def flush(self):
        self.logfile.flush()
        self.original_stderr.flush()

# Logging erorrs
log_handler = LogFileHandler('log.txt')
sys.stderr = log_handler

# Traceback
def handle_exception(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    log_handler.logfile.write("\n--- UNHANDLED EXCEPTION ---\n")
    log_handler.logfile.write("".join(traceback.format_exception(exc_type, exc_value, exc_traceback)))
    log_handler.logfile.write("\n---------------------------\n")
    log_handler.logfile.flush()

sys.excepthook = handle_exception

# MAIN FUNCTION
def main():
    init()

    while True:
        print("\n" + "="*50)
        print(f"{Style.BRIGHT}{Fore.GREEN}{LANG["app_title"]}{Style.RESET_ALL}")
        print(LANG["description"])

        parent_dir = os.path.dirname(MODS_PATH)
        version_file = os.path.join(parent_dir, "GameVersion.txt")
        if os.path.exists(version_file):
            with open(version_file, 'r', encoding='utf-8') as vf:
                print(f"\n{Style.BRIGHT}{Fore.BLUE}{LANG['game_version_label']}{Style.RESET_ALL} {Fore.CYAN}{vf.read().strip()}{Style.RESET_ALL}")
        else:
            print(LANG["game_version_not_found"])

        print("\n" + "\n".join(LANG["available_commands"]))
        choice = input(LANG["choose_command"])

        if choice == "1":
            list_by_ext()
        elif choice == "2":
            show_duplicates()
        elif choice == "3":
            show_invalid()
        elif choice == "4":
            list_by_date()
        elif choice == "5":
            date_input = input(LANG["enter_date_format"] + " ")
            try:
                datetime.strptime(date_input, "%Y-%m-%d")
                list_by_date(date_input)
            except ValueError:
                print(LANG["invalid_date_format"])
        elif choice == "6":
            find_and_manage_files()
        elif choice == "7":
            find_similar_files()
        elif choice == "8":
            edit_settings_menu()
        elif choice == "9":
            new_lang = change_language()
            if new_lang:
                LANG.update(new_lang)
        elif choice == "10":
            break
        else:
            print(LANG["unknown_command"])

if __name__ == "__main__":
    main()