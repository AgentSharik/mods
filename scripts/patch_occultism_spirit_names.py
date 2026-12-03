#!/usr/bin/env python3
"""Патч генератора имён духов Occultism: русская транслитерация слогов.

Occultism собирает имена духов из трёх массивов слогов в
com/klikli_dev/occultism/util/TextUtil.<clinit>:
  SYLLABLE1 — 59 начал, SYLLABLE2 — 64 середины, SYLLABLE3 — 59 окончаний.
generateName() склеивает случайные слоги из этих массивов.

Скрипт меняет ТОЛЬКО строковые константы пула класса TextUtil.class:
число, порядок и индексы констант не меняются, байткод не трогается.
Поэтому структура class-файла остаётся валидной, а все прочие строки
(пасхалки, имя мода, NBT-ключи) — прежними.

    python3 scripts/patch_occultism_spirit_names.py <src.jar> <out.jar>
    python3 scripts/patch_occultism_spirit_names.py <src.jar> --check

Проверка (--check) сверяет словарь со слогами в классе и печатает
несколько примеров имён, которые получит игрок.
"""
from __future__ import annotations

import hashlib
import random
import sys
import zipfile
from pathlib import Path

TARGET_CLASS = 'com/klikli_dev/occultism/util/TextUtil.class'

# Слоги из TextUtil.<clinit>: латиница -> кириллица.
# Транслитерация по звучанию; длина значения может отличаться от исходной,
# поэтому в пуле пересобирается запись UTF8 с новой длиной.
SYLLABLES = {
    # ——— начала (SYLLABLE1, 59 слогов) ———
    'Kr': 'Кар', 'Ca': 'Ка', 'Ra': 'Ра', 'Mrok': 'Мрок', 'Cru': 'Кру',
    'Ray': 'Рей', 'Bre': 'Бре', 'Zed': 'Зед', 'Drak': 'Драк', 'Mor': 'Мор',
    'Jag': 'Яг', 'Mer': 'Мер', 'Jar': 'Яр', 'Mjol': 'Мьол', 'Zork': 'Зорк',
    'Mad': 'Мад', 'Cry': 'Кри', 'Zur': 'Зур', 'Creo': 'Крео', 'Azak': 'Азак',
    'Azur': 'Азур', 'Rei': 'Рей', 'Cro': 'Кро', 'Mar': 'Мар', 'Luk': 'Лук',
    'Bar': 'Бар', 'Gor': 'Гор', 'Rak': 'Рак', 'Thr': 'Тар', 'Nar': 'Нар',
    'Vor': 'Вор', 'Fir': 'Фир', 'Trin': 'Трин', 'Drog': 'Дрог',
    'Karn': 'Карн', 'Gar': 'Гар', 'Ulf': 'Ульф', 'Hroth': 'Хрот',
    'Ald': 'Альд', 'Yng': 'Инг', 'Styr': 'Стир', 'Eir': 'Эйр',
    'Ein': 'Эйн', 'Sig': 'Сиг', 'Ket': 'Кет', 'Erl': 'Эрл', 'Haf': 'Хаф',
    'Bryn': 'Брин', 'Nid': 'Нид', 'Grim': 'Грим', 'Hol': 'Хол',
    'Fen': 'Фен', 'Sigr': 'Сигр', 'Geir': 'Гейр', 'Hyr': 'Хир',
    'Val': 'Вал', 'Har': 'Хар', 'Kol': 'Кол', 'Eyr': 'Эйр',
    # ——— середины (SYLLABLE2, 64 слога) ———
    'air': 'эйр', 'ir': 'ир', 'mi': 'ми', 'sor': 'сор', 'mee': 'ми',
    'clo': 'кло', 'red': 'ред', 'cra': 'кра', 'ark': 'арк', 'arc': 'арк',
    'miri': 'мири', 'lori': 'лори', 'cres': 'крес', 'mur': 'мур', 'zer': 'зер',
    'marac': 'марак', 'zoir': 'зойр', 'slamar': 'сламар', 'salmar': 'салмар',
    'urak': 'урак', 'tim': 'тим', 'jor': 'ёр', 'vyr': 'вир', 'dor': 'дор',
    'thor': 'тор', 'kyl': 'кил', 'lyn': 'лин', 'wyn': 'вин', 'wynn': 'вин',
    'lond': 'лонд', 'rond': 'ронд', 'vond': 'вонд', 'dorn': 'дорн',
    'korn': 'корн', 'morn': 'морн', 'gorn': 'горн', 'thorn': 'торн',
    'worn': 'ворн', 'norn': 'норн', 'rinn': 'рин', 'dell': 'дел',
    'bell': 'бел', 'vell': 'вел', 'fell': 'фел', 'kell': 'кел',
    'zell': 'зел', 'nir': 'нир', 'fir': 'фир', 'mir': 'мир', 'tir': 'тир',
    'sir': 'сир', 'vir': 'вир', 'zir': 'зир', 'lir': 'лир', 'jyr': 'юр',
    'ryl': 'рил', 'rym': 'рим', 'lym': 'лим', 'lon': 'лон', 'ron': 'рон',
    'myr': 'мир', 'myl': 'мил', 'myn': 'мин', 'ryn': 'рин',
    # ——— окончания (SYLLABLE3, 59 слогов) ———
    'd': 'д', 'ed': 'ед', 'es': 'ес', 'er': 'ер', 'der': 'дер',
    'tron': 'трон', 'med': 'мед', 'ure': 'уре', 'zur': 'зур', 'cred': 'кред',
    'aeus': 'ей', 'th': 'т', 'born': 'борн', 'thork': 'торк', 'fyr': 'фир',
    'lyr': 'лир', 'ryth': 'рит', 'drin': 'дрин', 'dryn': 'дрин',
    'kyr': 'кир', 'kyn': 'кин', 'lynd': 'линд', 'lind': 'линд',
    'lyne': 'лайн', 'line': 'лайн', 'ryne': 'рин', 'rine': 'рин',
    'thyr': 'тир', 'thyre': 'тире', 'vyn': 'вин', 'vin': 'вин',
    'vyne': 'вайн', 'vine': 'вайн', 'rynne': 'рин', 'rinne': 'рин',
    'syr': 'сир', 'syrn': 'сирн', 'zirn': 'зирн', 'zirne': 'зирн',
    'kylle': 'килле', 'dyr': 'дир', 'dorne': 'дорн', 'lor': 'лор',
    'lorne': 'лорн', 'mon': 'мон', 'morne': 'морн', 'thorne': 'торн',
    'vyrn': 'вирн', 'vyrne': 'вирн', 'wyrm': 'вирм',
}


def parse_constant_pool(data: bytes) -> tuple[list[dict], int]:
    """Разбирает пул констант. Возвращает список и смещение сразу после пула."""
    count = int.from_bytes(data[8:10], 'big')
    pool: list[dict | None] = [None] * count
    i = 10
    index = 1
    while index < count:
        tag = data[i]
        entry: dict = {'tag': tag, 'offset': i, 'end': None}
        i += 1
        if tag == 1:  # Utf8
            length = int.from_bytes(data[i:i + 2], 'big')
            entry['length_offset'] = i
            entry['value_offset'] = i + 2
            entry['value'] = data[i + 2:i + 2 + length].decode('utf-8', 'replace')
            i += 2 + length
        elif tag in (3, 4):  # Integer, Float
            entry['value'] = int.from_bytes(data[i:i + 4], 'big', signed=(tag == 3))
            i += 4
        elif tag in (5, 6):  # Long, Double занимают две записи пула
            i += 8
        elif tag in (7, 8, 16, 19, 20):
            entry['value'] = int.from_bytes(data[i:i + 2], 'big')
            i += 2
        elif tag in (9, 10, 11, 12, 17, 18):
            entry['value'] = (
                int.from_bytes(data[i:i + 2], 'big'),
                int.from_bytes(data[i + 2:i + 4], 'big'),
            )
            i += 4
        elif tag == 15:  # MethodHandle
            i += 3
        else:
            raise ValueError(f'неизвестный тег константы {tag} (индекс {index})')
        entry['end'] = i
        pool[index] = entry
        index += 2 if tag in (5, 6) else 1
    return pool, i


def class_strings(pool: list[dict | None]) -> list[str]:
    return [e['value'] for e in pool if e and e['tag'] == 1 and isinstance(e['value'], str)]


def rebuild(data: bytes, pool: list[dict | None], pool_end: int) -> tuple[bytes, int]:
    """Пересобирает class-файл с новыми UTF8-константами."""
    pieces: list[bytes] = [data[:10]]
    replaced = 0
    for entry in pool:
        if entry is None:
            continue
        if entry['tag'] == 1 and entry['value'] in SYLLABLES:
            cyr = SYLLABLES[entry['value']].encode('utf-8')
            pieces.append(b'\x01' + len(cyr).to_bytes(2, 'big') + cyr)
            replaced += 1
        else:
            pieces.append(data[entry['offset']:entry['end']])
    pieces.append(data[pool_end:])
    return b''.join(pieces), replaced


def validate(data: bytes) -> None:
    """Сверяет структуру class-файла после пересборки."""
    pool, pool_end = parse_constant_pool(data)
    assert data[8:10] == len(pool).to_bytes(2, 'big'), 'число констант изменилось'
    # поля и методы: имена и дескрипторы должны быть валидными UTF8-ссылками
    offset = pool_end + 6  # access_flags, this_class, super_class
    interfaces = int.from_bytes(data[offset:offset + 2], 'big')
    offset += 2 + 2 * interfaces
    assert offset < len(data), 'класс обрезан' 

    def attributes(pos: int) -> int:
        count = int.from_bytes(data[pos:pos + 2], 'big')
        pos += 2
        for _ in range(count):
            name_index = int.from_bytes(data[pos:pos + 2], 'big')
            assert pool[name_index] and pool[name_index]['tag'] == 1
            length = int.from_bytes(data[pos + 2:pos + 6], 'big')
            pos += 6 + length
        return pos

    fields = int.from_bytes(data[offset:offset + 2], 'big')
    offset += 2
    for _ in range(fields):
        offset += 6
        offset = attributes(offset)
    methods = int.from_bytes(data[offset:offset + 2], 'big')
    offset += 2
    for _ in range(methods):
        assert pool[int.from_bytes(data[offset + 2:offset + 4], 'big')]['tag'] == 1
        assert pool[int.from_bytes(data[offset + 4:offset + 6], 'big')]['tag'] == 1
        offset += 6
        offset = attributes(offset)
    offset = attributes(offset)  # атрибуты класса
    assert offset == len(data), f'лишние байты после класса: {len(data) - offset}'


def sample_names(seed: int = 7, count: int = 30) -> list[str]:
    groups = [
        [k for k in SYLLABLES if k in _GROUP1],
        [k for k in SYLLABLES if k in _GROUP2],
        [k for k in SYLLABLES if k in _GROUP3],
    ]
    rng = random.Random(seed)
    return [''.join(SYLLABLES[rng.choice(g)] for g in groups) for _ in range(count)]


_GROUP1 = {
    'Kr', 'Ca', 'Ra', 'Mrok', 'Cru', 'Ray', 'Bre', 'Zed', 'Drak', 'Mor',
    'Jag', 'Mer', 'Jar', 'Mjol', 'Zork', 'Mad', 'Cry', 'Zur', 'Creo', 'Azak',
    'Azur', 'Rei', 'Cro', 'Mar', 'Luk', 'Bar', 'Gor', 'Rak', 'Thr', 'Nar',
    'Vor', 'Fir', 'Trin', 'Drog', 'Karn', 'Gar', 'Ulf', 'Hroth', 'Ald', 'Yng',
    'Styr', 'Eir', 'Ein', 'Sig', 'Ket', 'Erl', 'Haf', 'Bryn', 'Nid', 'Grim',
    'Hol', 'Fen', 'Sigr', 'Geir', 'Hyr', 'Val', 'Har', 'Kol', 'Eyr',
}
_GROUP2 = {
    'air', 'ir', 'mi', 'sor', 'mee', 'clo', 'red', 'cra', 'ark', 'arc',
    'miri', 'lori', 'cres', 'mur', 'zer', 'marac', 'zoir', 'slamar',
    'salmar', 'urak', 'tim', 'jor', 'vyr', 'dor', 'thor', 'kyl', 'lyn',
    'wyn', 'wynn', 'lond', 'rond', 'vond', 'dorn', 'korn', 'morn', 'gorn',
    'thorn', 'worn', 'norn', 'rinn', 'dell', 'bell', 'vell', 'fell', 'kell',
    'zell', 'nir', 'fir', 'mir', 'tir', 'sir', 'vir', 'zir', 'lir', 'jyr',
    'ryl', 'rym', 'lym', 'lon', 'ron', 'myr', 'myl', 'myn', 'ryn',
}
_GROUP3 = {
    'd', 'ed', 'ark', 'arc', 'es', 'er', 'der', 'tron', 'med', 'ure',
    'zur', 'cred', 'mur', 'aeus', 'th', 'vyr', 'dor', 'morn', 'born',
    'thork', 'fyr', 'lyr', 'ryth', 'ryn', 'drin', 'dryn', 'kyr', 'kyn',
    'lynd', 'lind', 'lyne', 'line', 'ryne', 'rine', 'thyr', 'thyre',
    'vyn', 'vin', 'vyne', 'vine', 'rynne', 'rinne', 'syr', 'syrn', 'zirn',
    'zirne', 'kyl', 'kylle', 'dyr', 'dorne', 'lor', 'lorne', 'mon', 'morne',
    'thorn', 'thorne', 'vyrn', 'vyrne', 'wyrm',
}


def main() -> int:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    check_only = '--check' in sys.argv[2:]
    out = None if check_only else Path(sys.argv[2])

    with zipfile.ZipFile(src) as z:
        data = z.read(TARGET_CLASS)

    pool, pool_end = parse_constant_pool(data)
    strings = class_strings(pool)

    # Сверяем словарь с тем, что реально лежит в классе.
    latin = {s for s in strings if s in SYLLABLES}
    cyrillic = {v for v in SYLLABLES.values() if v in strings}
    if not latin and len(cyrillic) == len(set(SYLLABLES.values())):
        print('класс уже пропатчен: все слоги на кириллице')
        print('примеры имён:', ', '.join(sample_names()))
        return 0
    if not latin:
        print('ОШИБКА: в классе не найдено ни одного слога — версия мода изменилась')
        return 1

    missing = sorted(set(_GROUP1 | _GROUP2 | _GROUP3) - set(strings))
    extra = sorted(s for s in strings if s in SYLLABLES and s not in (_GROUP1 | _GROUP2 | _GROUP3))
    print(f'слогов в классе: {len(latin)} из {len(SYLLABLES)} в словаре')
    if missing:
        print('ОШИБКА: в классе нет слогов:', missing)
        return 1
    if extra:
        print('ВНИМАНИЕ: непонятные слоги:', extra)
    if set(SYLLABLES) != set(strings) & set(SYLLABLES):
        print('ВНИМАНИЕ: словарь шире класса')

    print('примеры имён:', ', '.join(sample_names()))

    if check_only:
        print('проверка пройдена')
        return 0

    patched, replaced = rebuild(data, pool, pool_end)
    validate(patched)
    left = [s for s in class_strings(parse_constant_pool(patched)[0]) if s in SYLLABLES]
    if left:
        print('ОШИБКА: остались латинские слоги:', left)
        return 1
    print(f'заменено слогов: {replaced}')

    # Собираем архив заново, меняя только TextUtil.class.
    tmp = out.with_suffix(out.suffix + '.tmp')
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(tmp, 'w') as zout:
        for info in zin.infolist():
            info._end_offset = None
            blob = zin.read(info)
            if info.filename == TARGET_CLASS:
                blob = patched
            new_info = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            new_info.compress_type = info.compress_type
            new_info.external_attr = info.external_attr
            new_info.create_system = info.create_system
            zout.writestr(new_info, blob)
    tmp.replace(out)

    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None, 'архив повреждён'
        assert z.read(TARGET_CLASS) == patched
    print('sha256:', hashlib.sha256(out.read_bytes()).hexdigest())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
