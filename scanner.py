#!/usr/bin/env python3
"""
DirScanner v2.1 - 300 потоков
Автор: h3air1
GitHub: https://github.com/h3air1/DirScanner
Telegram: @h3air1
Описание: 300 потоков, показывает ВСЁ
"""

import requests
import concurrent.futures
import argparse
from queue import Queue
import sys
import time
from colorama import init, Fore
import urllib3

# убираем варнинги ssl, они бесят
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
init(autoreset=True)


class DirScanner:
    def __init__(self, url, threads=300, timeout=8):  # 300 ПОТОКОВ!
        self.base_url = url.rstrip('/')
        self.threads = threads  # 300
        self.timeout = timeout
        self.queue = Queue()
        self.results = []

        # ЦВЕТА
        self.status_colors = {
            200: Fore.GREEN, 201: Fore.GREEN, 202: Fore.GREEN,
            204: Fore.GREEN, 206: Fore.GREEN,
            301: Fore.CYAN, 302: Fore.CYAN, 307: Fore.CYAN,
            401: Fore.MAGENTA, 403: Fore.YELLOW, 405: Fore.YELLOW,
            500: Fore.RED
        }

    def load_wordlist(self, filename):
        # загрузка словаря, utf-8 на всякий
        try:
            with open(filename, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    word = line.strip()
                    if word and not word.startswith('#'):
                        self.queue.put(word)
            count = self.queue.qsize()
            print(f"{Fore.GREEN}[+] Слов в словаре: {count}")
            return count
        except FileNotFoundError:
            print(f"{Fore.RED}[!] Файл {filename} не найден")
            sys.exit(1)

    def count_words_and_lines(self, content):
        try:
            text = content.decode('utf-8', errors='ignore')
            words = len(text.split())
            lines = text.count('\n') + 1
            return words, lines
        except:
            return 0, 0

    def check_one(self, word):
        # ВАЖНО: ffuf показывает путь как есть
        if word == '':
            ssilka = self.base_url
            display_word = '/'
        else:
            ssilka = f"{self.base_url}/{word}"
            display_word = word

        start_req = time.time()

        try:
            # юзер-агент как у хрома, иначе некоторые блокируют
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
            }

            # verify=False потому что на некоторых сертификаты кривые
            otvet = requests.get(
                ssilka,
                timeout=self.timeout,
                allow_redirects=False,
                verify=False,
                headers=headers
            )

            duration = int((time.time() - start_req) * 1000)
            words, lines = self.count_words_and_lines(otvet.content)

            return {
                'url': ssilka,
                'path': display_word,
                'status': otvet.status_code,
                'size': len(otvet.content),
                'words': words,
                'lines': lines,
                'duration': duration,
                'text': otvet.text,
                'location': otvet.headers.get('Location', '') if otvet.status_code in [301, 302, 307] else ''
            }

        except:
            # таймауты и коннект ерроры просто пропускаем
            return None

    def scan(self, wordlist_file):
        total = self.load_wordlist(wordlist_file)

        # ШАПКА КАК У FFUF
        print(f"\n{Fore.YELLOW}:: Method           : GET")
        print(f"{Fore.YELLOW}:: URL              : {self.base_url}/FUZZ")
        print(f"{Fore.YELLOW}:: Wordlist         : FUZZ: {wordlist_file}")
        print(f"{Fore.YELLOW}:: Follow redirects : false")
        print(f"{Fore.YELLOW}:: Timeout          : {self.timeout}")
        print(f"{Fore.YELLOW}:: Threads          : {self.threads}")
        print(f"{Fore.YELLOW}:: Matcher          : Response status: 200-299,301,302,307,401,403,405,500")
        print(f"{Fore.YELLOW}" + "_" * 65)

        start_time = time.time()
        completed = 0

        with concurrent.futures.ThreadPoolExecutor(max_workers=self.threads) as executor:
            # создаем задачи
            zadachi = [executor.submit(self.check_one, self.queue.get()) for _ in range(total)]

            for budushee in concurrent.futures.as_completed(zadachi):
                rezultat = budushee.result()
                completed += 1

                if rezultat:
                    status = rezultat['status']
                    show_result = False

                    if 200 <= status <= 299:
                        show_result = True
                    elif status in [301, 302, 307, 401, 403, 405, 500]:
                        show_result = True

                    if show_result:
                        # проверка на пустую страницу (иногда 200 но пусто)
                        if status == 200 and rezultat['size'] < 100 and "Nothing here" in rezultat['text']:
                            continue

                        color = self.status_colors.get(status, Fore.WHITE)
                        path_display = rezultat['path']

                        # ровняем колонку пути
                        if len(path_display) > 25: path_display = path_display[:22] + "..."

                        # Форматирование КАК У FFUF (ровная таблица)
                        out = f"{color}{path_display:25} [Status: {status}, Size: {rezultat['size']}, Words: {rezultat['words']}, Lines: {rezultat['lines']}, Dur: {rezultat['duration']}ms]"

                        if status in [301, 302, 307] and rezultat['location']:
                            kuda = rezultat['location']
                            if len(kuda) > 30: kuda = kuda[:27] + "..."
                            out += f" -> {kuda}"

                        print(out)
                        self.results.append(rezultat)

                # прогресс-бар самопальный
                if completed % 20 == 0 or completed == total:
                    elapsed = time.time() - start_time
                    req_sec = completed / elapsed if elapsed > 0 else 0
                    print(f"{Fore.BLUE}[Progress: {completed}/{total}] :: {req_sec:.1f} req/sec ::", end='\r')

        # ИТОГИ
        total_time = time.time() - start_time
        print(f"\n{Fore.CYAN}" + "_" * 65)
        print(
            f"{Fore.GREEN}:: Progress: [{completed}/{total}] :: Speed: {completed / total_time:.0f} req/sec :: Duration: [0:{int(total_time // 60):02d}:{int(total_time % 60):02d}] :: Results: {len(self.results)} ::")


def main():
    # парсим аргументы
    parser = argparse.ArgumentParser(
        description=f"{Fore.CYAN}DirScanner v2.1 by h3air1 (300 потоков){Fore.RESET}",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument('-u', '--url', required=True, help='URL для сканирования')
    parser.add_argument('-w', '--wordlist', default='wordlist.txt', help='Файл со словарем')
    parser.add_argument('-t', '--threads', type=int, default=300, help='Потоки (default: 300)')
    parser.add_argument('--timeout', type=int, default=8, help='Таймаут (default: 8)')

    args = parser.parse_args()

    # КРАСИВЫЙ ХАКЕРСКИЙ ЗАГОЛОВОК С r-строками (исправляет SyntaxWarning)
    print(rf"\n{Fore.CYAN}    ____  _      _____                                 ")
    print(rf"{Fore.CYAN}   / __ \(_)____/ ___/_________ _____  ____  ___  _____")
    print(rf"{Fore.CYAN}  / / / / / ___/\__ \/ ___/ __ `/ __ \/ __ \/ _ \/ ___/")
    print(rf"{Fore.CYAN} / /_/ / / /   ___/ / /__/ /_/ / / / / / / /  __/ /    ")
    print(rf"{Fore.CYAN}/_____/_/_/   /____/\___/\__,_/_/ /_/_/ /_/\___/_/     ")
    print(f"                                {Fore.WHITE}v2.1 by Telegram @h3air1\n")

    # запуск
    scanner = DirScanner(args.url, args.threads, args.timeout)
    scanner.scan(args.wordlist)
    print(f"\n{Fore.CYAN}[*] Сканирование завершено. Удачи в пентесте!")


if __name__ == "__main__":
    main()