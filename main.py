import asyncio
import logging
import math
import os
import random
import re
import sqlite3
import uuid
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

# --- СОСТОЯНИЯ ---
class QuizState(StatesGroup):
    playing = State()

# --- КОНФИГУРАЦИЯ ---
TOKEN = os.getenv("BOT_TOKEN")
DB_PATH = os.getenv("DB_PATH", "quiz_bot.db")
SESSION_SIZE = 10
POOL_TARGET_SIZE = 30
logging.basicConfig(level=logging.INFO)

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# --- РАЗДЕЛЫ И КЛАССЫ ---
SECTIONS = {
    "kinematics": "Кинематика",
    "dynamics": "Динамика",
    "conservation": "Законы сохранения",
    "statics": "Статика",
    "molecular": "Молекулярная физика",
    "thermodynamics": "Термодинамика",
    "electrostatics": "Электростатика",
    "dc_laws": "Законы постоянного тока",
    "magnetism": "Магнетизм",
    "oscillations": "Колебания",
    "optics": "Оптика",
}

SECTION_GRADES = {
    "kinematics": [7, 8, 9, 10, 11],
    "dynamics": [7, 8, 9, 10, 11],
    "conservation": [7, 8, 9, 10, 11],
    "statics": [7, 8, 9, 10, 11],
    "molecular": [8, 9, 10, 11],
    "thermodynamics": [8, 9, 10, 11],
    "electrostatics": [8, 9, 10, 11],
    "dc_laws": [8, 9, 10, 11],
    "magnetism": [8, 9, 10, 11],
    "oscillations": [9, 11],
    "optics": [8, 9, 11],
}

ALL_GRADES = [7, 8, 9, 10, 11]

# --- БАЗОВЫЕ КАРТОЧКИ (часть задач без opts — для ручного ввода) ---
BASE_BANK = {
    "theory": {
        "kinematics": [
            {"q": "Что показывает скорость при равномерном движении?", "opts": ["Пройденный путь за единицу времени", "Массу тела", "Силу тяжести", "Объём тела"], "ans": "Пройденный путь за единицу времени", "expl": "При равномерном движении v = S / t показывает путь за единицу времени."},
            {"q": "По какой формуле находят путь при равномерном движении?", "opts": ["S = v · t", "F = m · a", "A = F · S", "P = U · I"], "ans": "S = v · t", "expl": "Путь равен произведению скорости на время: S = v · t."},
            {"q": "В чём в СИ измеряется путь?", "opts": ["В метрах (м)", "В секундах (с)", "В килограммах (кг)", "В ньютонах (Н)"], "ans": "В метрах (м)", "expl": "Единица длины и пути в СИ — метр (м)."},
            {"q": "В чём в СИ измеряется ускорение?", "opts": ["м/с²", "м/с", "Н", "Дж"], "ans": "м/с²", "expl": "Ускорение показывает изменение скорости за секунду и измеряется в м/с²."},
            {"q": "Что означает ускорение, равное нулю?", "opts": ["Скорость не меняется", "Тело обязательно стоит", "Масса равна нулю", "Время остановлено"], "ans": "Скорость не меняется", "expl": "При a = 0 скорость постоянна."},
            {"q": "Что такое перемещение?", "opts": ["Направленный отрезок от начала к концу движения", "Длина всей траектории", "Средняя скорость", "Время пути"], "ans": "Направленный отрезок от начала к концу движения", "expl": "Перемещение соединяет начальную точку с конечной."},
            {"q": "Куда направлено центростремительное ускорение при движении по окружности?", "opts": ["К центру окружности", "По касательной вперёд", "От центра наружу", "Вверх"], "ans": "К центру окружности", "expl": "Центростремительное ускорение направлено к центру окружности."},
            {"q": "Как связана линейная скорость v и угловая ω при движении по окружности радиуса R?", "opts": ["v = ω · R", "v = ω / R", "v = R / ω", "v = ω² · R"], "ans": "v = ω · R", "expl": "Линейная скорость точки равна v = ω · R."},
        ],
        "dynamics": [
            {"q": "В чём в СИ измеряется сила?", "opts": ["В ньютонах (Н)", "В джоулях (Дж)", "В паскалях (Па)", "В ваттах (Вт)"], "ans": "В ньютонах (Н)", "expl": "Сила в СИ измеряется в ньютонах (Н)."},
            {"q": "Что является мерой инертности тела?", "opts": ["Масса", "Скорость", "Объём", "Давление"], "ans": "Масса", "expl": "Чем больше масса, тем труднее изменить скорость тела."},
            {"q": "Какая формула выражает второй закон Ньютона?", "opts": ["F = m · a", "v = S / t", "I = U / R", "A = F · S"], "ans": "F = m · a", "expl": "Второй закон Ньютона: F = m · a."},
            {"q": "Куда направлена сила трения скольжения?", "opts": ["Против относительного движения", "Всегда вертикально вниз", "Только вправо", "К центру Земли"], "ans": "Против относительного движения", "expl": "Сила трения скольжения направлена против относительного движения."},
            {"q": "Какой закон описывает силу упругости при малых деформациях?", "opts": ["Закон Гука", "Закон Кулона", "Закон Архимеда", "Закон Ома"], "ans": "Закон Гука", "expl": "Сила упругости прямо пропорциональна удлинению: Fупр = k · |Δl|."},
            {"q": "Какая формула выражает закон всемирного тяготения?", "opts": ["F = G · m₁m₂ / R²", "F = k · |q₁q₂| / r²", "F = B · I · l", "F = μ · N"], "ans": "F = G · m₁m₂ / R²", "expl": "Сила гравитации равна F = G · m₁m₂ / R²."},
            {"q": "Что называют весом тела?", "opts": ["Силу, с которой тело действует на опору или подвес", "Массу тела", "Силу трения", "Кинетическую энергию"], "ans": "Силу, с которой тело действует на опору или подвес", "expl": "Вес приложен к опоре или подвесу."},
            {"q": "Что такое невесомость?", "opts": ["Состояние, при котором вес тела равен нулю", "Отсутствие массы у тела", "Движение с постоянной скоростью", "Покой на горизонтальном столе"], "ans": "Состояние, при котором вес тела равен нулю", "expl": "При свободном падении вес P = 0."},
        ],
        "conservation": [
            {"q": "В чём в СИ измеряется механическая работа и энергия?", "opts": ["В джоулях (Дж)", "В ньютонах (Н)", "В ваттах (Вт)", "В вольтах (В)"], "ans": "В джоулях (Дж)", "expl": "Работа и энергия в СИ измеряются в джоулях (Дж)."},
            {"q": "Что такое мощность?", "opts": ["Работа, выполненная за единицу времени", "Произведение силы на путь", "Масса, делённая на объём", "Сила тяжести"], "ans": "Работа, выполненная за единицу времени", "expl": "Мощность N = A / t измеряется в ваттах (Вт)."},
            {"q": "По какой формуле рассчитывается импульс тела?", "opts": ["p = m · v", "E = m · g · h", "A = F · S", "N = A / t"], "ans": "p = m · v", "expl": "Импульс тела равен p = m · v."},
            {"q": "Чему равна кинетическая энергия тела массы m и скорости v?", "opts": ["mv² / 2", "m · g · h", "m · v", "F · S"], "ans": "mv² / 2", "expl": "Кинетическая энергия: Eк = mv² / 2."},
            {"q": "Чему равна потенциальная энергия тела массы m на высоте h?", "opts": ["m · g · h", "mv² / 2", "m · v", "p · V"], "ans": "m · g · h", "expl": "Потенциальная энергия в поле тяжести: Eп = m · g · h."},
            {"q": "Когда импульс замкнутой системы сохраняется?", "opts": ["Всегда в замкнутой системе тел", "Только в вакууме", "Только при движении вверх", "Никогда"], "ans": "Всегда в замкнутой системе тел", "expl": "Закон сохранения импульса выполняется для замкнутой системы."},
        ],
        "statics": [
            {"q": "В чём в СИ измеряется давление?", "opts": ["В паскалях (Па)", "В ньютонах (Н)", "В джоулях (Дж)", "В метрах (м)"], "ans": "В паскалях (Па)", "expl": "Давление p = F / S измеряется в паскалях (Па)."},
            {"q": "Какая сила выталкивает тело из жидкости или газа?", "opts": ["Сила Архимеда", "Сила трения", "Сила тяжести", "Сила упругости"], "ans": "Сила Архимеда", "expl": "Выталкивающая сила называется силой Архимеда."},
            {"q": "Что называют плечом силы?", "opts": ["Кратчайшее расстояние от оси вращения до линии действия силы", "Длину рычага", "Массу груза", "Силу"], "ans": "Кратчайшее расстояние от оси вращения до линии действия силы", "expl": "Плечо l — перпендикуляр от оси вращения до линии действия силы."},
            {"q": "Чему равен момент силы?", "opts": ["M = F · l", "M = F / l", "M = m · g · h", "M = p · V"], "ans": "M = F · l", "expl": "Момент силы M = F · l измеряется в Н·м."},
            {"q": "По какой формуле находят гидростатическое давление?", "opts": ["p = ρ · g · h", "p = m / V", "p = F · S", "p = U / I"], "ans": "p = ρ · g · h", "expl": "Давление столба жидкости: p = ρ · g · h."},
        ],
        "molecular": [
            {"q": "Как называется взаимное проникновение молекул одного вещества между молекулами другого?", "opts": ["Диффузия", "Конденсация", "Плавление", "Кипение"], "ans": "Диффузия", "expl": "Диффузия идёт за счёт теплового движения молекул."},
            {"q": "По какой формуле вычисляют плотность вещества?", "opts": ["ρ = m / V", "p = F / S", "v = S / t", "I = U / R"], "ans": "ρ = m / V", "expl": "Плотность равна массе, делённой на объём: ρ = m / V."},
            {"q": "В чём в СИ измеряется температура?", "opts": ["В кельвинах (К)", "В градусах Цельсия (°C)", "В джоулях (Дж)", "В паскалях (Па)"], "ans": "В кельвинах (К)", "expl": "Основная единица температуры в СИ — кельвин (К)."},
            {"q": "Как связана температура по Кельвину T и по Цельсию t?", "opts": ["T = t + 273", "T = t - 273", "T = 273 · t", "T = t / 273"], "ans": "T = t + 273", "expl": "T = t + 273 (точнее 273,15)."},
            {"q": "Какое уравнение связывает p, V, ν и T идеального газа?", "opts": ["pV = νRT", "F = ma", "U = IR", "E = mc²"], "ans": "pV = νRT", "expl": "Уравнение Менделеева — Клапейрона: pV = νRT."},
        ],
        "thermodynamics": [
            {"q": "В чём в СИ измеряется количество теплоты?", "opts": ["В джоулях (Дж)", "В ваттах (Вт)", "В амперах (А)", "В вольтах (В)"], "ans": "В джоулях (Дж)", "expl": "Количество теплоты измеряется в джоулях (Дж)."},
            {"q": "По какой формуле находят теплоту при нагревании или охлаждении?", "opts": ["Q = c · m · Δt", "Q = m · v² / 2", "A = F · S", "I = U / R"], "ans": "Q = c · m · Δt", "expl": "Q = c · m · Δt."},
            {"q": "Как называется переход газа или пара в жидкость?", "opts": ["Конденсация", "Плавление", "Испарение", "Сублимация"], "ans": "Конденсация", "expl": "Переход из газообразного состояния в жидкое называется конденсацией."},
            {"q": "Какой формулой выражается первое начало термодинамики?", "opts": ["Q = ΔU + A", "F = G·m₁m₂/R²", "p = ρgh", "λ = c/f"], "ans": "Q = ΔU + A", "expl": "Q = ΔU + A."},
            {"q": "Чему равна работа газа при постоянном давлении p?", "opts": ["A = p · ΔV", "A = 0 всегда", "A = m · g · h", "A = U · I · t"], "ans": "A = p · ΔV", "expl": "При изобарном процессе A = p · ΔV."},
        ],
        "electrostatics": [
            {"q": "Как взаимодействуют одноимённые электрические заряды?", "opts": ["Отталкиваются", "Притягиваются", "Не взаимодействуют", "Разряжаются"], "ans": "Отталкиваются", "expl": "Одноимённые заряды отталкиваются, разноимённые притягиваются."},
            {"q": "В чём в СИ измеряется электрический заряд?", "opts": ["В кулонах (Кл)", "В амперах (А)", "В вольтах (В)", "В омах (Ом)"], "ans": "В кулонах (Кл)", "expl": "Заряд в СИ измеряется в кулонах (Кл)."},
            {"q": "Какой закон описывает силу между двумя точечными зарядами?", "opts": ["Закон Кулона", "Закон Ома", "Закон Гука", "Закон Фарадея"], "ans": "Закон Кулона", "expl": "F = k · |q₁q₂| / r² — закон Кулона."},
            {"q": "В чём в СИ измеряется электроёмкость?", "opts": ["В фарадах (Ф)", "В омах (Ом)", "В теслах (Тл)", "В генри (Гн)"], "ans": "В фарадах (Ф)", "expl": "Электроёмкость измеряется в фарадах (Ф)."},
            {"q": "Что называют напряжённостью электрического поля?", "opts": ["Силу, действующую на единичный положительный пробный заряд", "Напряжение на резисторе", "Сопротивление проводника", "Магнитный поток"], "ans": "Силу, действующую на единичный положительный пробный заряд", "expl": "E = F / q."},
        ],
        "dc_laws": [
            {"q": "В чём в СИ измеряется сила тока?", "opts": ["В амперах (А)", "В вольтах (В)", "В омах (Ом)", "В ваттах (Вт)"], "ans": "В амперах (А)", "expl": "Сила тока измеряется в амперах (А)."},
            {"q": "В чём в СИ измеряется напряжение?", "opts": ["В вольтах (В)", "В амперах (А)", "В омах (Ом)", "В кулонах (Кл)"], "ans": "В вольтах (В)", "expl": "Напряжение измеряется в вольтах (В)."},
            {"q": "В чём в СИ измеряется электрическое сопротивление?", "opts": ["В омах (Ом)", "В амперах (А)", "В вольтах (В)", "В джоулях (Дж)"], "ans": "В омах (Ом)", "expl": "Сопротивление измеряется в омах (Ом)."},
            {"q": "Какая формула выражает закон Ома для участка цепи?", "opts": ["I = U / R", "F = m · a", "p = F / S", "Q = c · m · Δt"], "ans": "I = U / R", "expl": "I = U / R."},
            {"q": "Какая формула выражает закон Ома для полной цепи?", "opts": ["I = E / (R + r)", "I = U · R", "I = r / E", "I = E · (R + r)"], "ans": "I = E / (R + r)", "expl": "I = E / (R + r)."},
            {"q": "Какой закон описывает тепловое действие тока?", "opts": ["Закон Джоуля — Ленца", "Закон Архимеда", "Закон Гука", "Закон Паскаля"], "ans": "Закон Джоуля — Ленца", "expl": "Q = I² · R · t."},
        ],
        "magnetism": [
            {"q": "Сколько полюсов имеет постоянный магнит?", "opts": ["Два: северный (N) и южный (S)", "Один", "Три", "Ни одного"], "ans": "Два: северный (N) и южный (S)", "expl": "У магнита два полюса: N и S."},
            {"q": "Что создаёт магнитное поле вокруг проводника?", "opts": ["Электрический ток", "Свет лампы", "Атмосферное давление", "Звук"], "ans": "Электрический ток", "expl": "Движущиеся заряды (ток) создают магнитное поле."},
            {"q": "В чём в СИ измеряется магнитная индукция?", "opts": ["В теслах (Тл)", "В омах (Ом)", "В вольтах (В)", "В джоулях (Дж)"], "ans": "В теслах (Тл)", "expl": "Магнитная индукция измеряется в теслах (Тл)."},
            {"q": "Какая сила действует на проводник с током в магнитном поле?", "opts": ["Сила Ампера", "Сила тяжести", "Сила упругости", "Сила Архимеда"], "ans": "Сила Ампера", "expl": "Сила Ампера: FА = B · I · l · sin α."},
            {"q": "Какая сила действует на движущийся заряд в магнитном поле?", "opts": ["Сила Лоренца", "Сила трения", "Сила реакции опоры", "Сила тяжести"], "ans": "Сила Лоренца", "expl": "Сила Лоренца: FЛ = |q| · v · B · sin α."},
        ],
        "oscillations": [
            {"q": "Что называют периодом колебаний?", "opts": ["Время одного полного колебания", "Число колебаний за секунду", "Наибольшее отклонение от равновесия", "Длину нити"], "ans": "Время одного полного колебания", "expl": "Период T измеряется в секундах (с)."},
            {"q": "В чём в СИ измеряется частота колебаний?", "opts": ["В герцах (Гц)", "В метрах (м)", "В ньютонах (Н)", "В вольтах (В)"], "ans": "В герцах (Гц)", "expl": "Частота измеряется в герцах (Гц)."},
            {"q": "Какой формулой связаны период T и частота ν?", "opts": ["T = 1 / ν", "T = m · g", "T = U · I", "T = S / v"], "ans": "T = 1 / ν", "expl": "T = 1 / ν."},
            {"q": "Что такое резонанс?", "opts": ["Резкий рост амплитуды при совпадении частот", "Остановка маятника", "Отражение света", "Кипение воды"], "ans": "Резкий рост амплитуды при совпадении частот", "expl": "Резонанс возникает при совпадении частоты внешней силы с собственной частотой."},
        ],
        "optics": [
            {"q": "Чему примерно равна скорость света в вакууме?", "opts": ["300 000 км/с", "300 км/с", "30 км/с", "1 000 м/с"], "ans": "300 000 км/с", "expl": "Скорость света в вакууме c ≈ 300 000 км/с (3 · 10⁸ м/с)."},
            {"q": "Как называется изменение направления света на границе двух сред?", "opts": ["Преломление", "Отражение", "Поглощение", "Нагрев"], "ans": "Преломление", "expl": "На границе двух сред свет преломляется."},
            {"q": "В чём измеряется оптическая сила линзы?", "opts": ["В диоптриях (дптр)", "В амперах (А)", "В килограммах (кг)", "В джоулях (Дж)"], "ans": "В диоптриях (дптр)", "expl": "Оптическая сила D = 1 / F измеряется в диоптриях (дптр)."},
            {"q": "Какая формула связывает оптическую силу D и фокусное расстояние F?", "opts": ["D = 1 / F", "D = F / 2", "D = m · g", "D = U · I"], "ans": "D = 1 / F", "expl": "D = 1 / F (F в метрах)."},
            {"q": "Как называется разложение белого света в спектр при прохождении через призму?", "opts": ["Дисперсия", "Интерференция", "Поляризация", "Отражение"], "ans": "Дисперсия", "expl": "Дисперсия — зависимость показателя преломления от частоты/длины волны."},
        ],
    },
    "tasks": {
        "kinematics": [
            {"q": "Тело движется равномерно со скоростью {v} м/с в течение {t} с. Какой путь оно пройдёт (в м)?", "opts": None, "ans": "{s}", "expl": "S = v · t = {v} · {t} = {s} м."},
            {"q": "Тело прошло {s} м за {t} с при равномерном движении. Чему равна его скорость (в м/с)?", "opts": None, "ans": "{v}", "expl": "v = S / t = {s} / {t} = {v} м/с."},
            {"q": "Тело начало движение из состояния покоя с ускорением {a} м/с². Какую скорость оно разовьёт за {t} с (в м/с)?", "opts": ["{v_end} м/с", "{s_acc} м/с", "{a} м/с", "{t} м/с"], "ans": "{v_end} м/с", "expl": "v = a · t = {a} · {t} = {v_end} м/с."},
            {"q": "Тело движется из состояния покоя с ускорением {a} м/с². Какой путь оно пройдёт за {t} с (в м)?", "opts": None, "ans": "{s_acc}", "expl": "S = a · t² / 2 = {a} · {t}² / 2 = {s_acc} м."},
        ],
        "dynamics": [
            {"q": "Какая сила (в Н) сообщает телу массой {m} кг ускорение {a} м/с²?", "opts": None, "ans": "{f_ma}", "expl": "F = m · a = {m} · {a} = {f_ma} Н."},
            {"q": "Чему равна сила тяжести (в Н) для тела массой {m} кг при g = 10 м/с²?", "opts": ["{f_g} Н", "{m} Н", "{f_ma} Н", "0 Н"], "ans": "{f_g} Н", "expl": "Fтяж = m · g = {m} · 10 = {f_g} Н."},
            {"q": "Пружина жёсткостью {k} Н/м растянулась на {dl} м. Чему равна сила упругости (в Н)?", "opts": None, "ans": "{f_el}", "expl": "Fупр = k · |Δl| = {k} · {dl} = {f_el} Н."},
            {"q": "При силе реакции опоры {n_force} Н и коэффициенте трения {mu} найдите силу трения скольжения (в Н).", "opts": None, "ans": "{f_fr}", "expl": "Fтр = μ · N = {mu} · {n_force} = {f_fr} Н."},
        ],
        "conservation": [
            {"q": "Сила {f_a} Н совершает работу на пути {s_a} м вдоль направления силы. Найдите работу (в Дж).", "opts": None, "ans": "{work}", "expl": "A = F · S = {f_a} · {s_a} = {work} Дж."},
            {"q": "Механизм совершил работу {work} Дж за {t_p} с. Чему равна его мощность (в Вт)?", "opts": ["{power} Вт", "{work} Вт", "{t_p} Вт", "0 Вт"], "ans": "{power} Вт", "expl": "N = A / t = {work} / {t_p} = {power} Вт."},
            {"q": "Тело массой {m} кг движется со скоростью {v} м/с. Чему равен его импульс (в кг·м/с)?", "opts": None, "ans": "{imp}", "expl": "p = m · v = {m} · {v} = {imp} кг·м/с."},
            {"q": "Тело массой {m} кг подняли на высоту {h} м при g = 10 м/с². На сколько выросла потенциальная энергия (в Дж)?", "opts": None, "ans": "{ep}", "expl": "ΔEп = m · g · h = {m} · 10 · {h} = {ep} Дж."},
        ],
        "statics": [
            {"q": "Сила {f_p} Н действует перпендикулярно площади {area} м². Чему равно давление (в Па)?", "opts": None, "ans": "{press}", "expl": "p = F / S = {f_p} / {area} = {press} Па."},
            {"q": "К рычагу приложена сила {f_m} Н с плечом {arm} м. Чему равен момент силы (в Н·м)?", "opts": ["{mom} Н·м", "{f_m} Н·м", "{arm} Н·м", "0 Н·м"], "ans": "{mom} Н·м", "expl": "M = F · l = {f_m} · {arm} = {mom} Н·м."},
            {"q": "Найдите гидростатическое давление (в Па) в воде (ρ = 1000 кг/м³, g = 10 м/с³) на глубине {depth} м.", "opts": None, "ans": "{hydro}", "expl": "p = ρ · g · h = 1000 · 10 · {depth} = {hydro} Па."},
        ],
        "molecular": [
            {"q": "Масса тела {m_g} г, объём {vol_cm} см³. Чему равна плотность вещества (в г/см³)?", "opts": None, "ans": "{rho_gcm}", "expl": "ρ = m / V = {m_g} / {vol_cm} = {rho_gcm} г/см³."},
            {"q": "Чему равна абсолютная температура в кельвинах при {t_c} °C (округляя до T = t + 273)?", "opts": ["{t_k} К", "{t_c} К", "273 К", "0 К"], "ans": "{t_k} К", "expl": "T = t + 273 = {t_c} + 273 = {t_k} К."},
        ],
        "thermodynamics": [
            {"q": "Сколько теплоты (в кДж) нужно для нагревания {m_w} кг воды на {dt} °C (c = 4,2 кДж/(кг·°C))?", "opts": None, "ans": "{q_heat}", "expl": "Q = c · m · Δt = 4,2 · {m_w} · {dt} = {q_heat} кДж."},
            {"q": "Газ при постоянном давлении {p_kpa} кПа расширился на {dv_l} л (0,001 м³ на литр). Какую работу он совершил (в Дж)?", "opts": ["{a_gas} Дж", "{p_kpa} Дж", "{dv_l} Дж", "0 Дж"], "ans": "{a_gas} Дж", "expl": "A = p · ΔV = ({p_kpa} · 10³) · ({dv_l} · 10⁻³) = {a_gas} Дж."},
        ],
        "electrostatics": [
            {"q": "Через поперечное сечение проводника за {t_q} с прошёл заряд {q_c} Кл. Чему равна сила тока (в А)?", "opts": None, "ans": "{i_q}", "expl": "I = q / t = {q_c} / {t_q} = {i_q} А."},
            {"q": "На заряд {q_mc} мкКл действует сила {f_el_q} мН. Чему равна напряжённость поля (в кН/Кл)?", "opts": ["{e_field} кН/Кл", "{q_mc} кН/Кл", "{f_el_q} кН/Кл", "1 кН/Кл"], "ans": "{e_field} кН/Кл", "expl": "E = F / q = {f_el_q} мН / {q_mc} мкКл = {e_field} кН/Кл."},
        ],
        "dc_laws": [
            {"q": "Напряжение на резисторе {u_v} В, сопротивление {r_ohm} Ом. Чему равна сила тока (в А)?", "opts": None, "ans": "{i_ohm}", "expl": "I = U / R = {u_v} / {r_ohm} = {i_ohm} А."},
            {"q": "Сила тока в проводнике {i_p} А при напряжении {u_p} В. Чему равна мощность тока (в Вт)?", "opts": ["{p_el} Вт", "{i_p} Вт", "{u_p} Вт", "0 Вт"], "ans": "{p_el} Вт", "expl": "P = U · I = {u_p} · {i_p} = {p_el} Вт."},
            {"q": "Источник с ЭДС {emf} В и внутренним сопротивлением {r_int} Ом замкнут на резистор {r_ext} Ом. Найдите ток (в А).", "opts": None, "ans": "{i_full}", "expl": "I = E / (R + r) = {emf} / ({r_ext} + {r_int}) = {i_full} А."},
        ],
        "magnetism": [
            {"q": "На прямой проводник длиной {l_wire} м с током {i_amp} А, перпендикулярный полю {b_tes} Тл, действует сила Ампера (в Н):", "opts": None, "ans": "{f_amp}", "expl": "FА = B · I · l = {b_tes} · {i_amp} · {l_wire} = {f_amp} Н."},
            {"q": "Магнитный поток {flux_wb} мВб пронизывает контур за {t_ind} с. Чему равна средняя ЭДС индукции (в мВ)?", "opts": ["{emf_ind} мВ", "{flux_wb} мВ", "{t_ind} мВ", "0 мВ"], "ans": "{emf_ind} мВ", "expl": "Eи = ΔΦ / Δt = {flux_wb} / {t_ind} = {emf_ind} мВ."},
        ],
        "oscillations": [
            {"q": "Маятник совершает {n_osc} колебаний за {t_osc} с. Чему равен период колебаний (в с)?", "opts": None, "ans": "{period_n}", "expl": "T = t / N = {t_osc} / {n_osc} = {period_n} с."},
            {"q": "Частота колебаний равна {freq_hz} Гц. Чему равен период этих колебаний (в с)?", "opts": None, "ans": "{period_f}", "expl": "T = 1 / ν = 1 / {freq_hz} = {period_f} с."},
            {"q": "Длина волны {wave_len} м, скорость распространения {wave_spd} м/с. Чему равна частота волны (в Гц)?", "opts": ["{wave_freq} Гц", "{wave_len} Гц", "{wave_spd} Гц", "1 Гц"], "ans": "{wave_freq} Гц", "expl": "ν = v / λ = {wave_spd} / {wave_len} = {wave_freq} Гц."},
        ],
        "optics": [
            {"q": "Фокусное расстояние собирающей линзы {f_lens} м. Чему равна её оптическая сила (в дптр)?", "opts": None, "ans": "{d_power}", "expl": "D = 1 / F = 1 / {f_lens} = {d_power} дптр."},
            {"q": "Оптическая сила линзы равна {d_given} дптр. Чему равно её фокусное расстояние (в м)?", "opts": None, "ans": "{f_from_d}", "expl": "F = 1 / D = 1 / {d_given} = {f_from_d} м."},
            {"q": "Угол падения луча на плоское зеркало равен {angle_deg}°. Чему равен угол отражения (в градусах)?", "opts": ["{angle_deg}°", "{angle_comp}°", "90°", "0°"], "ans": "{angle_deg}°", "expl": "Угол отражения равен углу падения: β = α = {angle_deg}°."},
        ],
    },
}

def _fmt_num(val: float) -> str:
    rounded = round(val, 4)
    if abs(rounded - round(rounded)) < 1e-9:
        return str(int(round(rounded)))
    return str(rounded).replace(".", ",")

def _make_variant(template: dict, variant_idx: int, grade: int) -> dict:
    # Генерируем чистые числовые параметры под номер варианта и класс
    scale = 1 + (variant_idx % 5) * 0.5 + max(0, grade - 7) * 0.25
    v = round(10 * scale, 1)
    t = 2 + (variant_idx % 4)
    s = round(v * t, 2)
    a = 2 + (variant_idx % 4)
    v_end = round(a * t, 2)
    s_acc = round(0.5 * a * (t ** 2), 2)

    m = 2 + (variant_idx % 5)
    f_ma = round(m * a, 2)
    f_g = round(m * 10, 2)
    k = 100 * (1 + (variant_idx % 4))
    dl = round(0.05 * (1 + (variant_idx % 3)), 2)
    f_el = round(k * dl, 2)
    n_force = 20 * (1 + (variant_idx % 4))
    mu = round(0.1 * (1 + (variant_idx % 4)), 1)
    f_fr = round(mu * n_force, 2)

    f_a = 15 * (1 + (variant_idx % 4))
    s_a = 2 + (variant_idx % 5)
    work = round(f_a * s_a, 2)
    t_p = 2 + (variant_idx % 4)
    power = round(work / t_p, 2)
    imp = round(m * v, 2)
    h = 2 + (variant_idx % 5)
    ep = round(m * 10 * h, 2)

    f_p = 30 * (1 + (variant_idx % 4))
    area = round(0.02 * (1 + (variant_idx % 3)), 2)
    press = round(f_p / area, 2)
    f_m = 20 + 10 * (variant_idx % 4)
    arm = round(0.2 * (1 + (variant_idx % 4)), 1)
    mom = round(f_m * arm, 2)
    depth = 2 + (variant_idx % 5)
    hydro = round(1000 * 10 * depth, 2)

    rho_gcm = round(2 + 1.5 * (variant_idx % 4), 1)
    vol_cm = 10 * (1 + (variant_idx % 4))
    m_g = round(rho_gcm * vol_cm, 2)
    t_c = 17 + 10 * (variant_idx % 4)
    t_k = t_c + 273

    m_w = 1 + (variant_idx % 4)
    dt = 5 * (1 + (variant_idx % 4))
    q_heat = round(4.2 * m_w * dt, 2)
    p_kpa = 100 * (1 + (variant_idx % 3))
    dv_l = 2 * (1 + (variant_idx % 4))
    a_gas = round(p_kpa * dv_l, 2)

    t_q = 2 + (variant_idx % 4)
    q_c = round(2.0 * (1 + (variant_idx % 4)), 1)
    i_q = round(q_c / t_q, 2)
    q_mc = 2 * (1 + (variant_idx % 4))
    f_el_q = 10 * (1 + (variant_idx % 4))
    e_field = round(f_el_q / q_mc, 2)

    r_ohm = 2 * (1 + (variant_idx % 4))
    i_ohm = 2 + (variant_idx % 3)
    u_v = round(i_ohm * r_ohm, 2)
    i_p = 2 + (variant_idx % 4)
    u_p = 12 * (1 + (variant_idx % 3))
    p_el = round(u_p * i_p, 2)
    r_int = 1 + (variant_idx % 2)
    r_ext = 3 + (variant_idx % 4)
    i_full = 2 + (variant_idx % 3)
    emf = round(i_full * (r_ext + r_int), 2)

    l_wire = round(0.5 * (1 + (variant_idx % 3)), 1)
    i_amp = 2 + (variant_idx % 4)
    b_tes = round(0.2 * (1 + (variant_idx % 3)), 1)
    f_amp = round(b_tes * i_amp * l_wire, 2)
    t_ind = 2 + (variant_idx % 3)
    emf_ind = 15 * (1 + (variant_idx % 4))
    flux_wb = round(emf_ind * t_ind, 2)

    n_osc = 10 * (1 + (variant_idx % 3))
    t_osc = 5 * (1 + (variant_idx % 4))
    period_n = round(t_osc / n_osc, 2)
    freq_hz = 2 * (1 + (variant_idx % 4))
    period_f = round(1 / freq_hz, 2)
    wave_freq = 10 * (1 + (variant_idx % 4))
    wave_len = 2 + (variant_idx % 3)
    wave_spd = round(wave_freq * wave_len, 2)

    f_lens = round(0.25 * (1 + (variant_idx % 3)), 2)
    d_power = round(1 / f_lens, 2)
    d_given = 2 * (1 + (variant_idx % 4))
    f_from_d = round(1 / d_given, 2)
    angle_deg = 20 + 10 * (variant_idx % 4)
    angle_comp = 90 - angle_deg

    ctx = {
        "v": _fmt_num(v), "t": _fmt_num(t), "s": _fmt_num(s),
        "a": _fmt_num(a), "v_end": _fmt_num(v_end), "s_acc": _fmt_num(s_acc),
        "m": _fmt_num(m), "f_ma": _fmt_num(f_ma), "f_g": _fmt_num(f_g),
        "k": _fmt_num(k), "dl": _fmt_num(dl), "f_el": _fmt_num(f_el),
        "n_force": _fmt_num(n_force), "mu": _fmt_num(mu), "f_fr": _fmt_num(f_fr),
        "f_a": _fmt_num(f_a), "s_a": _fmt_num(s_a), "work": _fmt_num(work),
        "t_p": _fmt_num(t_p), "power": _fmt_num(power), "imp": _fmt_num(imp),
        "h": _fmt_num(h), "ep": _fmt_num(ep),
        "f_p": _fmt_num(f_p), "area": _fmt_num(area), "press": _fmt_num(press),
        "f_m": _fmt_num(f_m), "arm": _fmt_num(arm), "mom": _fmt_num(mom),
        "depth": _fmt_num(depth), "hydro": _fmt_num(hydro),
        "rho_gcm": _fmt_num(rho_gcm), "vol_cm": _fmt_num(vol_cm), "m_g": _fmt_num(m_g),
        "t_c": _fmt_num(t_c), "t_k": _fmt_num(t_k),
        "m_w": _fmt_num(m_w), "dt": _fmt_num(dt), "q_heat": _fmt_num(q_heat),
        "p_kpa": _fmt_num(p_kpa), "dv_l": _fmt_num(dv_l), "a_gas": _fmt_num(a_gas),
        "t_q": _fmt_num(t_q), "q_c": _fmt_num(q_c), "i_q": _fmt_num(i_q),
        "q_mc": _fmt_num(q_mc), "f_el_q": _fmt_num(f_el_q), "e_field": _fmt_num(e_field),
        "r_ohm": _fmt_num(r_ohm), "i_ohm": _fmt_num(i_ohm), "u_v": _fmt_num(u_v),
        "i_p": _fmt_num(i_p), "u_p": _fmt_num(u_p), "p_el": _fmt_num(p_el),
        "r_int": _fmt_num(r_int), "r_ext": _fmt_num(r_ext), "i_full": _fmt_num(i_full), "emf": _fmt_num(emf),
        "l_wire": _fmt_num(l_wire), "i_amp": _fmt_num(i_amp), "b_tes": _fmt_num(b_tes), "f_amp": _fmt_num(f_amp),
        "t_ind": _fmt_num(t_ind), "emf_ind": _fmt_num(emf_ind), "flux_wb": _fmt_num(flux_wb),
        "n_osc": _fmt_num(n_osc), "t_osc": _fmt_num(t_osc), "period_n": _fmt_num(period_n),
        "freq_hz": _fmt_num(freq_hz), "period_f": _fmt_num(period_f),
        "wave_freq": _fmt_num(wave_freq), "wave_len": _fmt_num(wave_len), "wave_spd": _fmt_num(wave_spd),
        "f_lens": _fmt_num(f_lens), "d_power": _fmt_num(d_power),
        "d_given": _fmt_num(d_given), "f_from_d": _fmt_num(f_from_d),
        "angle_deg": _fmt_num(angle_deg), "angle_comp": _fmt_num(angle_comp),
    }

    q_text = template["q"].format(**ctx)
    ans_text = template["ans"].format(**ctx)
    expl_text = template["expl"].format(**ctx)

    opts = None
    if template.get("opts") is not None:
        raw_opts = [o.format(**ctx) for o in template["opts"]]
        seen = []
        for o in raw_opts:
            if o not in seen:
                seen.append(o)
        fallbacks = [
            f"{_fmt_num(v + 5 + variant_idx)} м/с",
            f"{_fmt_num(max(1, m * 2 + variant_idx))} Н",
            f"{_fmt_num(10 + variant_idx * 3)} Дж",
            f"{_fmt_num(2 + variant_idx)} дптр",
        ]
        for fb in fallbacks:
            if len(seen) >= 4:
                break
            if fb != ans_text and fb not in seen:
                seen.append(fb)
        opts = seen[:4]

    return {
        "q": q_text,
        "opts": opts,
        "ans": ans_text,
        "expl": expl_text,
    }

def generate_pool(fmt: str, section: str, grade: int, target_size: int = POOL_TARGET_SIZE):
    sections_to_use = list(SECTIONS.keys()) if section == "all" else [section]
    templates = []
    for sec in sections_to_use:
        for tpl in BASE_BANK.get(fmt, {}).get(sec, []):
            templates.append((sec, tpl))

    if not templates:
        return []

    generated = []
    seen_q = set()
    variant_idx = 0
    while len(generated) < target_size and variant_idx < target_size * 4:
        sec, tpl = templates[variant_idx % len(templates)]
        item = _make_variant(tpl, variant_idx, grade)
        if item["q"] not in seen_q:
            seen_q.add(item["q"])
            generated.append({
                **item,
                "fmt": fmt,
                "sec": sec,
                "grade": grade,
            })
        variant_idx += 1

    return generated

# --- ПРОВЕРКА ОТВЕТОВ (включая ручной ввод) ---
def _normalize_str(text: str) -> str:
    cleaned = text.strip().lower().replace(",", ".")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned

def _extract_number(text: str):
    cleaned = _normalize_str(text)
    match = re.search(r"[-+]?\d+(?:\.\d+)?", cleaned)
    if not match:
        return None
    try:
        val = float(match.group(0))
        return val if math.isfinite(val) else None
    except ValueError:
        return None

def is_answer_correct(user_text: str, correct_ans: str) -> bool:
    u_norm = _normalize_str(user_text)
    c_norm = _normalize_str(correct_ans)
    if not u_norm:
        return False
    if u_norm == c_norm:
        return True

    # Если правильный ответ — число (или число + единица), допускаем ввод числа или числа с единицей
    c_num = _extract_number(c_norm)
    u_num = _extract_number(u_norm)
    if c_num is not None and u_num is not None:
        # Проверяем, что пользователь не вписал случайный текст с совсем другой единицей
        c_unit = re.sub(r"[-+]?\d+(?:\.\d+)?", "", c_norm).strip()
        u_unit = re.sub(r"[-+]?\d+(?:\.\d+)?", "", u_norm).strip()
        same_unit_or_plain = (not u_unit) or (u_unit == c_unit)
        if same_unit_or_plain and abs(u_num - c_num) <= max(1e-2, abs(c_num) * 1e-3):
            return True

    return False

# --- БАЗА ДАННЫХ (SQLite) ---
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_stats (
            user_id INTEGER PRIMARY KEY,
            total_answered INTEGER DEFAULT 0,
            total_correct INTEGER DEFAULT 0
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS mistakes (
            user_id INTEGER,
            fmt TEXT,
            section TEXT,
            grade INTEGER,
            question TEXT,
            correct_ans TEXT,
            expl TEXT,
            PRIMARY KEY (user_id, fmt, question)
        )
    """)
    conn.commit()
    conn.close()

def record_answer(user_id: int, fmt: str, section: str, grade: int, item: dict, is_correct: bool):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO user_stats (user_id, total_answered, total_correct)
        VALUES (?, 1, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            total_answered = total_answered + 1,
            total_correct = total_correct + excluded.total_correct
    """, (user_id, 1 if is_correct else 0))

    if is_correct:
        cur.execute("DELETE FROM mistakes WHERE user_id = ? AND fmt = ? AND question = ?", (user_id, fmt, item["q"]))
    else:
        cur.execute("""
            INSERT INTO mistakes (user_id, fmt, section, grade, question, correct_ans, expl)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, fmt, question) DO UPDATE SET
                section = excluded.section,
                grade = excluded.grade,
                correct_ans = excluded.correct_ans,
                expl = excluded.expl
        """, (user_id, fmt, section, grade, item["q"], item["ans"], item["expl"]))

    conn.commit()
    conn.close()

def get_stats(user_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT total_answered, total_correct FROM user_stats WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    cur.execute("SELECT COUNT(*) FROM mistakes WHERE user_id = ?", (user_id,))
    mistakes_count = cur.fetchone()[0]
    conn.close()
    answered = row[0] if row else 0
    correct = row[1] if row else 0
    return answered, correct, mistakes_count

def get_mistakes_items(user_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT fmt, section, grade, question, correct_ans, expl FROM mistakes WHERE user_id = ?", (user_id,))
    rows = cur.fetchall()
    conn.close()

    items = []
    for fmt, sec, grade, q, ans, expl in rows:
        items.append({
            "fmt": fmt,
            "sec": sec,
            "grade": grade,
            "q": q,
            "opts": None,
            "ans": ans,
            "expl": expl,
        })
    return items

# --- ПОДГОТОВКА СЕССИИ (РОВНО 10 ЗАДАНИЙ ИЗ ~30) ---
def build_session(fmt: str, section: str, grade: int, user_id: int):
    if fmt == "mistakes":
        raw = get_mistakes_items(user_id)
        random.shuffle(raw)
        chosen = raw[:SESSION_SIZE]
    else:
        pool = generate_pool(fmt, section, grade, target_size=POOL_TARGET_SIZE)
        random.shuffle(pool)
        chosen = pool[:SESSION_SIZE]

    prepared = []
    for it in chosen:
        opts = list(it["opts"]) if it.get("opts") else None
        if opts:
            random.shuffle(opts)
        prepared.append({
            "fmt": it.get("fmt", fmt),
            "sec": it["sec"],
            "grade": it.get("grade", grade),
            "q": it["q"],
            "opts": opts,
            "ans": it["ans"],
            "expl": it["expl"],
        })
    return prepared

def format_label(fmt: str) -> str:
    return "Теория" if fmt == "theory" else "Задачи"

def format_question_header(q_idx: int, total: int, item: dict, section: str, fmt: str) -> str:
    sec_tag = f" • {SECTIONS[item['sec']]}" if section == "all" or fmt == "mistakes" else ""
    input_hint = "\n✍️ _Введи ответ сообщением_" if not item.get("opts") else ""
    return f"**Задание {q_idx + 1}/{total}**{sec_tag}{input_hint}:\n{item['q']}"

# --- КЛАВИАТУРЫ ---
def get_format_keyboard(mistakes_count: int = 0):
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="📖 Теория (вопросы)", callback_data="fmt_theory"))
    builder.row(types.InlineKeyboardButton(text="🧮 Задачи", callback_data="fmt_tasks"))
    if mistakes_count > 0:
        builder.row(types.InlineKeyboardButton(text=f"🛠 Ошибки ({mistakes_count})", callback_data="start_mistakes"))
    builder.row(types.InlineKeyboardButton(text="📊 Моя статистика", callback_data="show_stats"))
    return builder.as_markup()

def get_sections_keyboard(fmt: str):
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="🎲 Все разделы (микс)", callback_data=f"sec_{fmt}_all"))
    for key, title in SECTIONS.items():
        builder.row(types.InlineKeyboardButton(text=title, callback_data=f"sec_{fmt}_{key}"))
    builder.row(types.InlineKeyboardButton(text="⬅️ Выбор режима", callback_data="back_to_menu"))
    return builder.as_markup()

def get_grades_keyboard(fmt: str, section: str):
    grades = ALL_GRADES if section == "all" else SECTION_GRADES.get(section, ALL_GRADES)
    builder = InlineKeyboardBuilder()
    row_btns = [
        types.InlineKeyboardButton(text=f"{g} класс", callback_data=f"run_{fmt}_{section}_{g}")
        for g in grades
    ]
    for i in range(0, len(row_btns), 2):
        builder.row(*row_btns[i:i + 2])
    builder.row(types.InlineKeyboardButton(text="⬅️ Назад к разделам", callback_data=f"fmt_{fmt}"))
    return builder.as_markup()

def get_question_keyboard(session_id: str, q_idx: int, opts):
    builder = InlineKeyboardBuilder()
    if opts:
        for idx, opt in enumerate(opts):
            builder.row(types.InlineKeyboardButton(text=opt, callback_data=f"ans_{session_id}_{q_idx}_{idx}"))
    else:
        builder.row(types.InlineKeyboardButton(text="⏭ Пропустить задание", callback_data=f"skip_{session_id}_{q_idx}"))
    builder.row(types.InlineKeyboardButton(text="🛑 Завершить", callback_data=f"stop_{session_id}"))
    return builder.as_markup()

def get_next_keyboard(session_id: str, next_q: int):
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="Следующий ➡️", callback_data=f"next_{session_id}_{next_q}"))
    builder.row(types.InlineKeyboardButton(text="🛑 Завершить", callback_data=f"stop_{session_id}"))
    return builder.as_markup()

def get_finish_keyboard(fmt: str, section: str, grade: int, mistakes_count: int):
    builder = InlineKeyboardBuilder()
    if fmt in ("theory", "tasks"):
        builder.row(types.InlineKeyboardButton(text="🔁 Пройти ещё раз", callback_data=f"run_{fmt}_{section}_{grade}"))
        builder.row(types.InlineKeyboardButton(text="📚 Другой раздел / класс", callback_data=f"fmt_{fmt}"))
    if mistakes_count > 0 and fmt != "mistakes":
        builder.row(types.InlineKeyboardButton(text=f"🛠 Ошибки ({mistakes_count})", callback_data="start_mistakes"))
    builder.row(types.InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu"))
    return builder.as_markup()

async def _process_step_result(
    message_or_cb,
    state: FSMContext,
    user_id: int,
    sid: str,
    q_idx: int,
    is_correct: bool,
    skipped: bool = False,
    edit_existing: bool = True,
):
    data = await state.get_data()
    questions = data.get("questions", [])
    item = questions[q_idx]

    score = data.get("score", 0) + (1 if is_correct else 0)
    await state.update_data(score=score, answered_count=q_idx + 1)
    record_answer(
        user_id,
        item.get("fmt", data.get("fmt", "theory")),
        item["sec"],
        item.get("grade", data.get("grade", 0)),
        item,
        is_correct,
    )

    if is_correct:
        status = "✅ **Верно!**"
    elif skipped:
        status = f"⏭ **Пропущено.** Правильный ответ: *{item['ans']}*"
    else:
        status = f"❌ **Неверно.** Правильный ответ: *{item['ans']}*"

    body = f"{status}\n\nℹ️ {item['expl']}"
    next_q = q_idx + 1

    if next_q < len(questions):
        markup = get_next_keyboard(sid, next_q)
        if edit_existing and isinstance(message_or_cb, types.CallbackQuery):
            await message_or_cb.message.edit_text(body, reply_markup=markup, parse_mode="Markdown")
        else:
            msg = message_or_cb.message if isinstance(message_or_cb, types.CallbackQuery) else message_or_cb
            await msg.answer(body, reply_markup=markup, parse_mode="Markdown")
    else:
        total = len(questions)
        pct = int((score / total) * 100)
        _, _, mistakes_count = get_stats(user_id)
        fmt = data.get("fmt", "theory")
        sec = data.get("section", "all")
        grd = data.get("grade", 0)
        await state.clear()
        final_text = (
            f"{body}\n\n🏁 **Завершено!**\n"
            f"📊 Результат: **{score}/{total}** (**{pct}%**)"
        )
        markup = get_finish_keyboard(fmt, sec, grd, mistakes_count)
        if edit_existing and isinstance(message_or_cb, types.CallbackQuery):
            await message_or_cb.message.edit_text(final_text, reply_markup=markup, parse_mode="Markdown")
        else:
            msg = message_or_cb.message if isinstance(message_or_cb, types.CallbackQuery) else message_or_cb
            await msg.answer(final_text, reply_markup=markup, parse_mode="Markdown")

# --- ОБРАБОТЧИКИ ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    _, _, mistakes_count = get_stats(message.from_user.id)
    await message.answer(
        "👋 Привет! Что хочешь потренировать сегодня?",
        reply_markup=get_format_keyboard(mistakes_count),
    )

@dp.callback_query(F.data == "back_to_menu")
async def back_to_menu(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    _, _, mistakes_count = get_stats(callback.from_user.id)
    await callback.message.edit_text(
        "Что хочешь потренировать сегодня?",
        reply_markup=get_format_keyboard(mistakes_count),
    )
    await callback.answer()

@dp.callback_query(F.data == "show_stats")
async def show_stats(callback: types.CallbackQuery):
    answered, correct, mistakes_count = get_stats(callback.from_user.id)
    pct = int((correct / answered) * 100) if answered > 0 else 0
    builder = InlineKeyboardBuilder()
    if mistakes_count > 0:
        builder.row(types.InlineKeyboardButton(text=f"🛠 Разобрать ошибки ({mistakes_count})", callback_data="start_mistakes"))
    builder.row(types.InlineKeyboardButton(text="🏠 В меню", callback_data="back_to_menu"))
    await callback.message.edit_text(
        f"📊 **Твоя статистика**\n\n"
        f"• Отвечено: **{answered}**\n"
        f"• Верных ответов: **{correct}**\n"
        f"• Точность: **{pct}%**\n"
        f"• Ошибок в списке: **{mistakes_count}**",
        reply_markup=builder.as_markup(),
        parse_mode="Markdown",
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("fmt_"))
async def choose_section(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    fmt = callback.data.replace("fmt_", "", 1)
    await callback.message.edit_text(
        f"**{format_label(fmt)}** — выбери раздел:",
        reply_markup=get_sections_keyboard(fmt),
        parse_mode="Markdown",
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("sec_"))
async def choose_grade(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    _, fmt, section = callback.data.split("_", 2)
    sec_name = "Все разделы" if section == "all" else SECTIONS[section]
    await callback.message.edit_text(
        f"**{format_label(fmt)}** • **{sec_name}**\nВыбери класс:",
        reply_markup=get_grades_keyboard(fmt, section),
        parse_mode="Markdown",
    )
    await callback.answer()

@dp.callback_query(F.data == "start_mistakes")
async def start_mistakes(callback: types.CallbackQuery, state: FSMContext):
    questions = build_session("mistakes", "all", 0, callback.from_user.id)
    if not questions:
        _, _, mistakes_count = get_stats(callback.from_user.id)
        await callback.message.edit_text(
            "🎉 Ошибок пока нет! Выбери режим в главном меню:",
            reply_markup=get_format_keyboard(mistakes_count),
        )
        await callback.answer()
        return

    session_id = uuid.uuid4().hex[:8]
    await state.set_state(QuizState.playing)
    await state.update_data(
        session_id=session_id,
        fmt="mistakes",
        section="all",
        grade=0,
        questions=questions,
        score=0,
        answered_count=0,
    )
    q0 = questions[0]
    await callback.message.edit_text(
        f"🛠 **Работа над ошибками**\n\n{format_question_header(0, len(questions), q0, 'all', 'mistakes')}",
        reply_markup=get_question_keyboard(session_id, 0, q0["opts"]),
        parse_mode="Markdown",
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("run_"))
async def run_quiz(callback: types.CallbackQuery, state: FSMContext):
    _, fmt, section, grade_s = callback.data.split("_", 3)
    grade = int(grade_s)
    questions = build_session(fmt, section, grade, callback.from_user.id)

    if not questions:
        await callback.answer("Для этой комбинации пока нет заданий", show_alert=True)
        return

    session_id = uuid.uuid4().hex[:8]
    await state.set_state(QuizState.playing)
    await state.update_data(
        session_id=session_id,
        fmt=fmt,
        section=section,
        grade=grade,
        questions=questions,
        score=0,
        answered_count=0,
    )

    sec_name = "Все разделы" if section == "all" else SECTIONS[section]
    q0 = questions[0]
    await callback.message.edit_text(
        f"🚀 **{format_label(fmt)}** • **{sec_name}** • **{grade} класс**\n\n"
        f"{format_question_header(0, len(questions), q0, section, fmt)}",
        reply_markup=get_question_keyboard(session_id, 0, q0["opts"]),
        parse_mode="Markdown",
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("ans_"))
async def check_answer_callback(callback: types.CallbackQuery, state: FSMContext):
    parts = callback.data.split("_")
    if len(parts) != 4:
        await callback.answer("Кнопка устарела", show_alert=False)
        return

    _, sid, q_idx_s, a_idx_s = parts
    data = await state.get_data()
    if data.get("session_id") != sid or not data.get("questions"):
        await callback.answer("Этот тест уже завершён. Нажми /start.", show_alert=False)
        return

    q_idx, a_idx = int(q_idx_s), int(a_idx_s)
    questions = data["questions"]
    if q_idx >= len(questions) or not questions[q_idx].get("opts") or a_idx >= len(questions[q_idx]["opts"]):
        await callback.answer("Кнопка устарела", show_alert=False)
        return

    if data.get("answered_count", 0) != q_idx:
        await callback.answer("На этот вопрос уже дан ответ", show_alert=False)
        return

    chosen = questions[q_idx]["opts"][a_idx]
    correct = is_answer_correct(chosen, questions[q_idx]["ans"])
    await _process_step_result(callback, state, callback.from_user.id, sid, q_idx, correct, skipped=False, edit_existing=True)
    await callback.answer()

@dp.callback_query(F.data.startswith("skip_"))
async def skip_question(callback: types.CallbackQuery, state: FSMContext):
    parts = callback.data.split("_")
    if len(parts) != 3:
        await callback.answer("Кнопка устарела", show_alert=False)
        return

    _, sid, q_idx_s = parts
    data = await state.get_data()
    if data.get("session_id") != sid or not data.get("questions"):
        await callback.answer("Этот тест уже завершён. Нажми /start.", show_alert=False)
        return

    q_idx = int(q_idx_s)
    if data.get("answered_count", 0) != q_idx or q_idx >= len(data["questions"]):
        await callback.answer("Кнопка устарела", show_alert=False)
        return

    await _process_step_result(callback, state, callback.from_user.id, sid, q_idx, False, skipped=True, edit_existing=True)
    await callback.answer()

@dp.message(QuizState.playing, F.text)
async def check_text_answer(message: types.Message, state: FSMContext):
    if message.text.startswith("/"):
        return

    data = await state.get_data()
    questions = data.get("questions", [])
    q_idx = data.get("answered_count", 0)
    sid = data.get("session_id")

    if not sid or not questions or q_idx >= len(questions):
        return

    item = questions[q_idx]
    if item.get("opts"):
        await message.answer("Выбери один из вариантов на кнопках ниже или нажми «Завершить».")
        return

    correct = is_answer_correct(message.text, item["ans"])
    await _process_step_result(message, state, message.from_user.id, sid, q_idx, correct, skipped=False, edit_existing=False)

@dp.callback_query(F.data.startswith("next_"))
async def show_next_question(callback: types.CallbackQuery, state: FSMContext):
    parts = callback.data.split("_")
    if len(parts) != 3:
        await callback.answer("Кнопка устарела", show_alert=False)
        return

    _, sid, q_idx_s = parts
    data = await state.get_data()
    if data.get("session_id") != sid or not data.get("questions"):
        await callback.answer("Этот тест уже завершён. Нажми /start.", show_alert=False)
        return

    q_idx = int(q_idx_s)
    questions = data["questions"]
    if q_idx >= len(questions):
        await callback.answer("Кнопка устарела", show_alert=False)
        return

    item = questions[q_idx]
    await callback.message.edit_text(
        format_question_header(q_idx, len(questions), item, data.get("section", "all"), data.get("fmt", "theory")),
        reply_markup=get_question_keyboard(sid, q_idx, item["opts"]),
        parse_mode="Markdown",
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("stop_"))
async def stop_quiz(callback: types.CallbackQuery, state: FSMContext):
    sid = callback.data.replace("stop_", "", 1)
    data = await state.get_data()
    if data.get("session_id") != sid:
        await callback.answer("Тест уже завершён", show_alert=False)
        return

    score = data.get("score", 0)
    answered_count = data.get("answered_count", 0)
    fmt = data.get("fmt", "theory")
    sec = data.get("section", "all")
    grd = data.get("grade", 0)
    await state.clear()
    _, _, mistakes_count = get_stats(callback.from_user.id)

    await callback.message.edit_text(
        f"🛑 **Остановлено**\n"
        f"Выполнено: **{answered_count}**, верно: **{score}**.",
        reply_markup=get_finish_keyboard(fmt, sec, grd, mistakes_count),
        parse_mode="Markdown",
    )
    await callback.answer()

# --- ВЕБ-СЕРВЕР ДЛЯ RENDER ---
async def handle(request):
    return web.Response(text="Bot is running!")

async def main():
    init_db()
    app = web.Application()
    app.router.add_get("/", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
