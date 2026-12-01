# Russian font mapping & localization helpers for Just Natsuki (v1.3.5) [RU]

init -998 python:
    config.default_language = "russian"
    if persistent.language is None or persistent.language == "":
        persistent.language = "russian"
    if persistent.language == "russian":
        renpy.game.preferences.language = "russian"
    elif persistent.language == "english":
        renpy.game.preferences.language = None

init -900 python:
    JN_RU_FONT_MAP = {
        "mod_assets/fonts/natsuki.ttf": "tl/russian/fonts/Rotonda.ttf",
        "gui/font/RifficFree-Bold.ttf": "tl/russian/fonts/v_CCBellyLaugh.ttf",
        "gui/font/Halogen.ttf": "tl/russian/fonts/PTM55F.ttf",
        "gui/font/VerilySerifMono.otf": "tl/russian/fonts/consola.ttf",
        "gui/font/Aller_Rg.ttf": "tl/russian/fonts/Rotonda.ttf",
        "gui/font/Vera.ttf": "tl/russian/fonts/Rotonda.ttf",
        "gui/font/s1.ttf": "tl/russian/fonts/Rotonda.ttf",
    }

    def jn_is_ru():
        return (getattr(persistent, "language", None) == "russian") or (renpy.game.preferences.language == "russian")

    def jn_ru_pick(ru_val, en_val):
        return ru_val if jn_is_ru() else en_val

    def jn_tr(text):
        try:
            return renpy.translate_string(text)
        except Exception:
            return text

    def jn_tr_eye_colour(val):
        if jn_is_ru():
            m = {
                "Amber": u"янтарные",
                "Blue": u"голубые",
                "Brown": u"карие",
                "Grey": u"серые",
                "Green": u"зелёные",
                "Hazel": u"ореховые",
                "Mixed": u"разноцветные",
            }
            return m.get(val, u"спокойные")
        return (val or "calm").lower()

    def jn_tr_hair_colour(val):
        if jn_is_ru():
            m = {
                "Auburn": u"каштаново-рыжие",
                "Black": u"чёрные",
                "Blond": u"светлые",
                "Brown": u"каштановые",
                "Grey": u"пепельные",
                "Red": u"рыжие",
                "White": u"белые",
            }
            return m.get(val, u"блестящие")
        return (val or "shiny").lower()

    def jn_tr_hair_length(val):
        if jn_is_ru():
            m = {
                "Short": u"короткие",
                "Mid-length": u"средней длины",
                "Long": u"длинные",
            }
            return m.get(val, u"")
        return (val or "").lower()

    def jn_tr_drink(val):
        if jn_is_ru():
            return {
                "tea": u"чая",
                "coffee": u"кофе",
            }.get(val, val or u"чая")
        return val or ""

    def jn_tr_pet(val):
        if jn_is_ru():
            return {
                "birds": u"птицы",
                "cats": u"кошки",
                "chameleons": u"хамелеоны",
                "dogs": u"собаки",
                "ferrets": u"хорьки",
                "fish": u"рыбки",
                "frogs": u"лягушки",
                "geckos": u"гекконы",
                "gerbils": u"песчанки",
                "guinea_pigs": u"морские свинки",
                "hamsters": u"хомячки",
                "horses": u"лошади",
                "insects": u"насекомые",
                "lizards": u"ящерицы",
                "mice": u"мышки",
                "rats": u"крыски",
                "rabbits": u"кролики",
                "snakes": u"змеи",
                "something_else": u"питомцы",
            }.get(val, val or u"питомцы")
        return val or ""

    def jn_format_birthday(day, month_int, en_month_name, en_ordinal):
        if jn_is_ru():
            months_gen = {
                1: u"января", 2: u"февраля", 3: u"марта", 4: u"апреля",
                5: u"мая", 6: u"июня", 7: u"июля", 8: u"августа",
                9: u"сентября", 10: u"октября", 11: u"ноября", 12: u"декабря",
            }
            return u"{0} {1}".format(day, months_gen.get(month_int, unicode(month_int)))
        return "{0} {1}{2}".format(en_month_name, day, en_ordinal)

    def jn_sync_n_name():
        try:
            cur = getattr(persistent, "_jn_nicknames_natsuki_current_nickname", "Natsuki")
            if cur in (None, "", "Natsuki", u"Нацуки"):
                store.n_name = u"Нацуки" if jn_is_ru() else "Natsuki"
        except Exception:
            pass

    def jn_apply_ru_fonts():
        is_ru = jn_is_ru()
        if is_ru:
            for src_font, dst_font in JN_RU_FONT_MAP.items():
                config.font_replacement_map[(src_font, False, False)] = (dst_font, False, False)
                config.font_replacement_map[(src_font, True, False)] = (dst_font, True, False)
                config.font_replacement_map[(src_font, False, True)] = (dst_font, False, True)
                config.font_replacement_map[(src_font, True, True)] = (dst_font, True, True)
        else:
            for src_font in JN_RU_FONT_MAP.keys():
                for b in (False, True):
                    for i in (False, True):
                        config.font_replacement_map.pop((src_font, b, i), None)

        jn_sync_n_name()
        try:
            layout.QUIT = jn_tr("Are you sure you want to quit?")
            layout.MAIN_MENU = jn_tr("Are you sure you want to return to the main menu?\nThis will lose unsaved progress.")
            layout.ARE_YOU_SURE = jn_tr("Are you sure?")
            layout.DELETE_SAVE = jn_tr("Are you sure you want to delete this save?")
            layout.OVERWRITE_SAVE = jn_tr("Are you sure you want to overwrite your save?")
            layout.LOADING = jn_tr("Loading will lose unsaved progress.\nAre you sure you want to do this?")
        except Exception:
            pass

    def jn_switch_language(lang):
        if lang == "russian":
            persistent.language = "russian"
            renpy.change_language("russian")
        elif lang is None or lang == "english":
            persistent.language = "english"
            renpy.change_language(None)
        else:
            persistent.language = lang
            renpy.change_language(lang)
        if renpy.android:
            try:
                from jnius import autoclass
                JnBridge = autoclass("org.renpy.android.JnBridge".encode("utf-8"))
                JnBridge.setPreferredLanguage(("ru" if lang == "russian" else "en").encode("utf-8"))
            except Exception:
                pass
        jn_apply_ru_fonts()
        renpy.save_persistent()
        renpy.restart_interaction()

init 1200 python:
    jn_apply_ru_fonts()
