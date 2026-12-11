# Funny → JVM: финальный проект

## Статус перед сдачей

Исходники, примеры, CLI, тесты, отчёты и сценарий защиты подготовлены. В среде подготовки нет `java`, `javac`, `javap`: **JVM-приёмка не выполнена**. Файл `generated/tests.json` честно содержит `jvm_status: not_run`. Python-тесты и генерация class-файлов выполнены; это не доказывает, что JVM примет байт-код. Перед сдачей обязательны `python3 run_tests.py` и `python3 demo.py` на машине с JDK. При сбое надо исправить код, а не ожидания тестов.

## Установка в существующий репозиторий

Распаковать `funny_project` в корень вашего TVDSL рядом с `homeworks` и существующим `project`. Ничего из HW01–HW06 и `project/project_spec.md` не перезаписывается. Все следующие команды выполняются в `funny_project`.

Требуется Python **3.10+**, JDK **8+**, команды `java`, `javac`, `javap` в PATH. Python-пакетов, pip, Maven, ASM и Jasmin не требуется. Python напрямую формирует байт-код; `javac` нужен только для Java-рантайма и внешнего runner.

С чистого клона после добавления каталога в репозиторий:

```bash
git clone --branch HW01 https://github.com/Borus25/TVDSL.git
cd TVDSL/funny_project
python3 --version
java -version
javac -version
python3 run_tests.py
python3 demo.py
```

Эти команды предполагают, что каталог проекта уже сохранён в клонируемой ветке; архив сам ничего не публикует на GitHub. Проверка только Python без JDK возможна, но не считается приёмкой:

```bash
python3 run_tests.py --allow-no-java
python3 demo.py --python-only
```

## CLI и сквозной пример

```bash
python3 funny.py tokens examples/demo.funny
python3 funny.py ast examples/demo.funny
python3 funny.py tac examples/demo.funny
python3 funny.py cfg examples/demo.funny
python3 funny.py opt examples/demo.funny
python3 funny.py compile examples/demo.funny --class-name Demo --out build/demo
python3 funny.py run examples/demo.funny --class-name Demo --out build/demo --args '[20]' --runtime-asserts
javap -c -classpath build/demo Demo
```

Ожидаемый результат запуска `main(20)` — `4`. `compile` создаёт class без вызова Java; `run` дополнительно компилирует рантайм и вызывает `java -Xverify:all`. Из одного модуля порождается один `public final` класс с `public static` методами. Рантайм и runner — отдельные общие классы.

`build/demo` содержит `Demo.class`, `ast.json`, `ir_before.json`, `ir_after.json`, `cfg_*.dot`; после `run` также классы рантайма. `--no-opt` выключает использование оптимизированного IR в backend. Ошибки разбора/типов имеют `line:col`; ошибки JVM идут в stderr с ненулевым кодом.

```bash
python3 funny.py run examples/tuple.funny --function divide --args '[17,5]'
python3 funny.py run examples/arrays.funny --args '[[7,8]]'
python3 funny.py run examples/factorial.funny --function fact --args '[6]'
python3 funny.py run examples/hw6.funny --function copyPos --args '[[0,4,-2,7],[0,0,0,0]]'
```

Ожидается `[3,2]`, `7099`, `720`, `[4,7,0,0]`. В PowerShell используйте одинарные кавычки вокруг JSON; в cmd экранирование отличается. `python3 demo.py` избегает shell-кавычек и работает через список аргументов subprocess.

## Отрицательные примеры

Следующие команды должны завершаться с ошибкой (это успешная демонстрация диагностики):

```bash
python3 funny.py ast examples/bad_type.funny
python3 funny.py ast examples/bad_parameter.funny
python3 funny.py run examples/divzero.funny --args '[0]'
python3 funny.py run examples/bounds.funny --args '[[1]]'
python3 funny.py run examples/bad_assert.funny --args '[-1]' --runtime-asserts
```

Ожидаются `E_TYPE`, `E_READONLY`, `ArithmeticException`, `ArrayIndexOutOfBoundsException`, `AssertionError`. Без `--runtime-asserts` последний пример возвращает `-1`, контрактные выражения не вычисляются.

## Язык и ограничения

Поддержаны курсный синтаксис без `function` и совместимый вариант `function`/`var` из HW03; `int[]` и `array<int>`; `uses`; именные результаты; локальный вывод типов по первому присваиванию; блоки и shadowing; арифметика, сравнения, короткое замыкание; рекурсия; кортежные вызовы; неизменяемые массивы. Параметры, включая элементы параметров-массивов, доступны только для чтения.

`requires` допускается до `returns` (курс) и после (HW03). Формулы и кванторы разбираются и типизируются как статические аннотации, но **не доказываются**. При `--runtime-asserts` доступны бескванторные аннотации, раскрываются нерекурсивные формулы; неограниченные кванторы отвергаются явной ошибкой. `assume` в этом режиме — динамическая проверка, а не доказанная гипотеза SMT. Без флага все аннотации удаляются из исполняемой части после типизации.

Многозначные результаты должны быть `int`, ABI — `int[]`; смешанные кортежи с массивами не поддержаны. Один результат-массив разрешён. Нет first-class функций, вложенных массивов, SMT/VC и общего доказательства эквивалентности оптимизаций. Локальные значения до первого присваивания в backend инициализируются 0/false/null; спецификация не обещает значений для таких чтений. Нулевые массивы не создаются автоматически.

Class-файл — version 49, принимаемый JVM 8+; не требуется StackMapTable. Ограничения эмиттера проверяются: не более 256 локальных слотов, 255 параметров-слотов, размер метода до 65535 байт, смещения переходов signed 16-bit. Бесконечные программы `run` ограничены 30 секундами внешнего процесса.

## Связь с домашними работами

Это отдельная проектная реализация, а не переименованный HW04-интерпретатор. Сохранены алгоритмы и принципы HW01–HW04, но формат AST и frontend расширены отдельно под курсный синтаксис и кортежи. Новый лексер регулярный, а не табличный ДКА HW01. Это архитектурное отличие явно отмечено в отчётах.

Реальная интеграционная проверка CFG с вашим HW04 (не запускалась здесь, поскольку полный checkout не загружен):

```bash
python3 hw4_bridge.py examples/demo.funny --hw4-dir ../homeworks/HW04
python3 regression_homeworks.py --homeworks ../homeworks
```

Первая команда загружает настоящий `HW04/ir.py` и сравнивает его CFG с проектным на общем TAC. Вторая запускает старые тесты HW01–HW06, пишет логи и проверяет SHA256 содержимого их тестовых файлов до/после. HW05 с моделью «запрос–ответ» не считается моделью стека проекта; HW06 — источник примеров и рассуждений, не автоматический VC-бонус.

## Что сдавать

Весь каталог исходников, `tests`, `examples`, `runtime`, актуальный README и `docs/report-final.md`; отчёты T0/T1 приложены как описание текущего состояния, не как поддельная история промежуточных дедлайнов. `docs/DEFENSE.md` — подробный текст защиты, `demo.py` — автоматизированный прогон.

Опционально скопируйте `ci/funny-project.yml` в `.github/workflows/funny-project.yml` вашего репозитория: CI установит JDK и выполнит строгие тесты. Это ещё не запущенный CI и не подтверждение его успеха.

Тег ставится только на реально проверенный коммит. Не создавайте задним числом t0/t1 и не выдавайте новый код за сданный на прошлых контрольных точках. После успешной локальной приёмки сохраните изменения осмысленными коммитами, затем вручную поставьте `final` (если он ещё не занят) и отправьте тег. В архиве Git-история не создаётся и репозиторий не изменяется.
