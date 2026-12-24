#!/usr/bin/env bash
# Запуск sc-machine с C++-агентом ЛР3 (Учёт рабочего времени).
#
#   ./run-cpp-agent.sh                 # запуск машины
#   ./run-cpp-agent.sh --build         # пересобрать модуль
#   ./run-cpp-agent.sh --kb            # пересобрать базу знаний
#   ./run-cpp-agent.sh --check         # после старта проверить агента
#   ./run-cpp-agent.sh --no-web        # не запускать sc-web
#
# Путь к ostis-example-app можно переопределить: OSTIS_APP_DIR=/path ./run-cpp-agent.sh

set -euo pipefail

PROBLEM_SOLVER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB_DIR="$(cd "$PROBLEM_SOLVER_DIR/.." && pwd)"
APP_DIR="${OSTIS_APP_DIR:-/home/maksim/Documents/labs/tools/ostis-example-app}"

MODULE_DIR="$PROBLEM_SOLVER_DIR/build/Release/extensions"
MODULE_SO="$MODULE_DIR/libworking-time-processing-module.so"
KB_DIR="$LAB_DIR/ostis/kb.bin"
CONFIG="$LAB_DIR/ostis/ostis-example-app.ini"
BUILDER="$APP_DIR/install/sc-machine/bin/sc-builder"
MACHINE="$APP_DIR/install/sc-machine/bin/sc-machine"

BUILD_MODULE=0
BUILD_KB=0
START_WEB=1
RUN_CHECK=0
WEB_PID=""

usage() {
    sed -n '2,15p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

for arg in "$@"; do
    case "$arg" in
        --build) BUILD_MODULE=1 ;;
        --kb) BUILD_KB=1 ;;
        --no-web) START_WEB=0 ;;
        --check) RUN_CHECK=1 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Неизвестный аргумент: $arg"; usage; exit 1 ;;
    esac
done

cleanup() {
    if [[ -n "$WEB_PID" ]]; then
        kill "$WEB_PID" 2>/dev/null || true
    fi
}
trap cleanup EXIT

port_busy() {
    local port="$1"
    if command -v ss >/dev/null 2>&1; then
        ss -ltn 2>/dev/null | grep -qE "[:.]${port}[[:space:]]"
    else
        (exec 3<>"/dev/tcp/127.0.0.1/${port}") 2>/dev/null
    fi
}

if [[ ! -d "$APP_DIR" ]]; then
    echo "Не найден ostis-example-app: $APP_DIR"
    exit 1
fi

if port_busy 8090; then
    echo "Порт 8090 уже занят другой sc-машиной. Остановите её и повторите запуск."
    exit 1
fi

if [[ "$BUILD_MODULE" -eq 1 || ! -f "$MODULE_SO" ]]; then
    echo "== Сборка C++-модуля =="
    cd "$PROBLEM_SOLVER_DIR"
    if [[ ! -d build/Release ]]; then
        conan install . --build=missing
    fi
    cmake --preset conan-release
    cmake --build --preset conan-release
    echo
fi

if [[ "$BUILD_KB" -eq 1 || ! -d "$KB_DIR" ]]; then
    echo "== Пересборка базы знаний =="
    (cd "$LAB_DIR/ostis" && "$BUILDER" -i repo.path -o kb.bin --clear)
    echo
fi

if [[ "$START_WEB" -eq 1 && -d "$APP_DIR/interface/sc-web/.venv" ]]; then
    if port_busy 8080; then
        echo "Веб-интерфейс уже запущен на порту 8080."
    else
        echo "== Запуск веб-интерфейса =="
        (
            cd "$APP_DIR/interface/sc-web"
            exec .venv/bin/python server/app.py
        ) > "$PROBLEM_SOLVER_DIR/build/web.log" 2>&1 &
        WEB_PID=$!
        echo "Веб-интерфейс: http://localhost:8080"
    fi
fi

export LD_LIBRARY_PATH="$APP_DIR/install/sc-machine/lib:$APP_DIR/install/scp-machine/lib:$APP_DIR/install/scl-machine/lib:$APP_DIR/install/fixed-search-strategy-template-processing-module/lib:${LD_LIBRARY_PATH:-}"

EXTENSIONS="$APP_DIR/install/sc-machine/lib/extensions"
EXTENSIONS="$EXTENSIONS;$APP_DIR/install/scp-machine/lib/extensions"
EXTENSIONS="$EXTENSIONS;$APP_DIR/install/scl-machine/lib/extensions"
EXTENSIONS="$EXTENSIONS;$APP_DIR/install/fixed-search-strategy-template-processing-module/lib/extensions"
EXTENSIONS="$EXTENSIONS;$MODULE_DIR"

echo
echo "== Запуск sc-машины с C++-агентом =="
echo "База знаний: $KB_DIR"
echo "Модуль:      $MODULE_SO"
echo "Остановка:   Ctrl+C"
echo

"$MACHINE" -s "$KB_DIR" -e "$EXTENSIONS" -c "$CONFIG" &
MACHINE_PID=$!

if [[ "$RUN_CHECK" -eq 1 ]]; then
    for _ in $(seq 1 300); do
        port_busy 8090 && break
        sleep 0.1
    done
    echo
    echo "== Проверка C++-агента =="
    "$APP_DIR/interface/sc-web/.venv/bin/python" \
        "$PROBLEM_SOLVER_DIR/tools/check_agents.py" || true
    echo
fi

wait "$MACHINE_PID" || true