default persistent.jn_show_affinity_hud = True

init python:
    import os

    if renpy.android:
        from jnius import autoclass
        JnBridge = autoclass("org.renpy.android.JnBridge".encode("utf-8"))
        PythonSDLActivity = autoclass("org.renpy.android.PythonSDLActivity".encode("utf-8"))

        def jn_toggle_sys_keyboard():
            try:
                JnBridge.toggleSystemKeyboard()
            except Exception:
                pass

        def jn_toggle_vkb():
            try:
                JnBridge.toggleVirtualKeyboard()
            except Exception:
                pass

        def jn_is_ext_backup_enabled():
            try:
                return bool(JnBridge.isExtBackupEnabledForGame())
            except Exception:
                return True

        def jn_toggle_ext_backup():
            try:
                enabled = bool(JnBridge.toggleExtBackupForGame())
                _msg = u"Авто-бэкап включён (Documents/JustNatsuki_RU)" if enabled else u"Авто-бэкап отключён"
                JnBridge.showToastMessage(_msg.encode("utf-8"))
            except Exception:
                pass

        def jn_backup_now():
            try:
                JnBridge.syncSavesToExternalAsync(PythonSDLActivity.mActivity)
                JnBridge.showToastMessage(u"Бэкап сохраняется в Documents/JustNatsuki_RU".encode("utf-8"))
            except Exception:
                pass

        def jn_toast(msg):
            try:
                if isinstance(msg, unicode):
                    msg = msg.encode("utf-8")
                JnBridge.showToastMessage(msg)
            except Exception:
                pass
    else:
        def jn_toggle_sys_keyboard():
            pass

        def jn_toggle_vkb():
            pass

        def jn_is_ext_backup_enabled():
            return False

        def jn_toggle_ext_backup():
            pass

        def jn_backup_now():
            pass

        def jn_toast(msg):
            pass

    JN_GIFTS_MENU = [
        (
            u"Принадлежности для вечеринки",
            "party_supplies.nats",
            u"Для Дня рождения Нацуки (1 мая) — кладёт party_supplies.nats в characters/"
        ),
    ]

    jn_last_gift_status = u""
    jn_port_tab = "gifts"

    def jn_gift_exists(filename):
        try:
            return os.path.exists(os.path.join(config.basedir, "characters", filename))
        except Exception:
            return False

    def jn_give_gift(filename, title_ru):
        global jn_last_gift_status
        try:
            chars_dir = os.path.join(config.basedir, "characters")
            if not os.path.isdir(chars_dir):
                os.makedirs(chars_dir)
            fpath = os.path.join(chars_dir, filename)
            with open(fpath, "wb") as f:
                f.write(b"gift")
            jn_last_gift_status = u"Подарок «%s» (%s) создан в characters/!" % (title_ru, filename)
            jn_toast(u"Подарок «%s» добавлен в characters/" % title_ru)
        except Exception as e:
            jn_last_gift_status = u"Ошибка: %s" % unicode(e)

    def jn_remove_gift(filename, title_ru):
        global jn_last_gift_status
        try:
            fpath = os.path.join(config.basedir, "characters", filename)
            if os.path.exists(fpath):
                os.remove(fpath)
                jn_last_gift_status = u"Файл %s удалён из characters/." % filename
            else:
                jn_last_gift_status = u"Файл %s не найден." % filename
        except Exception as e:
            jn_last_gift_status = u"Ошибка: %s" % unicode(e)

    def jn_get_hud_stats():
        try:
            pts = float(persistent.affinity or 0.0)
        except Exception:
            pts = 0.0
        try:
            st = Natsuki._getAffinityState()
        except Exception:
            st = jn_affinity.NORMAL

        # 9 states from jn_affinity (RUINED=1 .. LOVE=9)
        tier_map = {
            jn_affinity.RUINED: (1, u"Разрушена", "#7F1D1D"),
            jn_affinity.BROKEN: (2, u"Сломлена", "#991B1B"),
            jn_affinity.DISTRESSED: (3, u"Огорчена", "#DC2626"),
            jn_affinity.UPSET: (4, u"Расстроена", "#EA580C"),
            jn_affinity.NORMAL: (5, u"Нормально", "#D97706"),
            jn_affinity.HAPPY: (6, u"Довольна", "#EAB308"),
            jn_affinity.AFFECTIONATE: (7, u"Привязана", "#EC4899"),
            jn_affinity.ENAMORED: (8, u"Влюблена", "#F472B6"),
            jn_affinity.LOVE: (9, u"Любовь", "#FF5FA2"),
        }
        lvl, label_ru, bar_color = tier_map.get(st, (5, u"Нормально", "#D97706"))
        is_love = (lvl >= 7)
        try:
            days = int(jn_utils.get_total_gameplay_days())
        except Exception:
            days = 0
        try:
            visits = int(persistent.jn_total_visit_count or 0)
        except Exception:
            visits = 0
        return lvl, label_ru, bar_color, pts, is_love, days, visits

screen jn_android_kb_btn():
    if renpy.android:
        zorder 120
        button:
            xpos 1100
            ypos 14
            xysize (110, 36)
            background "#2A1220CC"
            hover_background "#52203DEE"
            action Show("jn_port_menu")
            text "⚙ Порт" size 17 color "#FFFFFF" align (0.5, 0.5) font "DejaVuSans.ttf"
        button:
            xpos 1218
            ypos 14
            xysize (48, 36)
            background "#2A1220CC"
            hover_background "#52203DEE"
            action Function(jn_toggle_sys_keyboard)
            text "⌨" size 20 color "#FFFFFF" align (0.5, 0.5) font "DejaVuSans.ttf"

screen jn_affinity_hud():
    if (
        persistent.jn_show_affinity_hud
        and not main_menu
        and jn_introduction.JNIntroductionStates(persistent.jn_introduction_state) == jn_introduction.JNIntroductionStates.complete
        and not Natsuki.isInGame()
        and not renpy.get_screen("poem_view")
        and not renpy.get_screen("preferences")
        and not renpy.get_screen("history")
        and not renpy.get_screen("hotkeys")
    ):
        zorder 110
        $ _lvl, _lbl, _clr, _pts, _love, _days, _visits = jn_get_hud_stats()
        frame:
            xpos 1266
            ypos 706
            xanchor 1.0
            yanchor 1.0
            padding (10, 7)
            background "#1D0E17CC"
            vbox:
                spacing 4
                hbox:
                    spacing 7
                    text ("♥" if _love else "♡") size 16 color ("#FF6FA9" if _love else "#E5B8CC") font "DejaVuSans.ttf" yalign 0.5
                    text (u"%s %d/9" % (_lbl, _lvl)) size 14 color "#FFF0F6" font "DejaVuSans.ttf" yalign 0.5
                    text ("(%.0f)" % _pts) size 13 color "#F9A8D4" font "DejaVuSans.ttf" yalign 0.5
                fixed:
                    xysize (190, 8)
                    add "#3F1A2E"
                    frame:
                        xysize (max(6, int(190 * _lvl / 9)), 8)
                        background _clr

screen jn_port_menu():
    modal True
    zorder 220

    add Solid("#000000AA")

    frame:
        align (0.5, 0.5)
        xsize 920
        ysize 600
        padding (24, 20)
        background "#20101AF2"

        vbox:
            spacing 14

            hbox:
                xfill True
                text "Меню порта — Just Natsuki [[RU]" size 26 color "#FFF0F6" font "DejaVuSans.ttf" yalign 0.5
                textbutton "✕ Закрыть":
                    align (1.0, 0.5)
                    background "#4D1D37"
                    hover_background "#752A54"
                    padding (14, 6)
                    text_font "DejaVuSans.ttf"
                    text_size 18
                    text_color "#FFFFFF"
                    action Hide("jn_port_menu")

            hbox:
                spacing 12
                textbutton "★ Подарки (.nats)":
                    background ("#BE185D" if jn_port_tab == "gifts" else "#38182A")
                    hover_background "#DB2777"
                    padding (16, 8)
                    text_font "DejaVuSans.ttf"
                    text_size 18
                    text_color "#FFFFFF"
                    action SetVariable("jn_port_tab", "gifts")
                textbutton "⚙ Настройки и статус":
                    background ("#BE185D" if jn_port_tab == "settings" else "#38182A")
                    hover_background "#DB2777"
                    padding (16, 8)
                    text_font "DejaVuSans.ttf"
                    text_size 18
                    text_color "#FFFFFF"
                    action SetVariable("jn_port_tab", "settings")

            if jn_port_tab == "gifts":
                text "Нажми на подарок — файл создастся в папке characters/ (как на ПК):" size 16 color "#F9A8D4" font "DejaVuSans.ttf"
                if jn_last_gift_status:
                    text jn_last_gift_status size 16 color "#86EFAC" font "DejaVuSans.ttf"

                vbox:
                    spacing 10
                    for _g_title, _g_file, _g_desc in JN_GIFTS_MENU:
                        $ _exists = jn_gift_exists(_g_file)
                        frame:
                            xfill True
                            padding (14, 12)
                            background "#2F1523"
                            hbox:
                                xfill True
                                vbox:
                                    spacing 4
                                    text (_g_title + (u"  (в characters/ ✓)" if _exists else "")) size 18 color "#FFF0F6" font "DejaVuSans.ttf"
                                    text _g_desc size 14 color "#FBCFE8" font "DejaVuSans.ttf"
                                hbox:
                                    spacing 8
                                    align (1.0, 0.5)
                                    textbutton "Создать":
                                        background "#BE185D"
                                        hover_background "#DB2777"
                                        padding (14, 8)
                                        text_font "DejaVuSans.ttf"
                                        text_size 16
                                        text_color "#FFFFFF"
                                        action Function(jn_give_gift, _g_file, _g_title)
                                    if _exists:
                                        textbutton "Удалить":
                                            background "#4D1D37"
                                            hover_background "#752A54"
                                            padding (12, 8)
                                            text_font "DejaVuSans.ttf"
                                            text_size 16
                                            text_color "#FFFFFF"
                                            action Function(jn_remove_gift, _g_file, _g_title)

                    frame:
                        xfill True
                        padding (14, 12)
                        background "#28121E"
                        vbox:
                            spacing 6
                            text "О нарядах и подарках в Just Natsuki v1.3.5:" size 17 color "#FDE68A" font "DejaVuSans.ttf"
                            text "• В текущей ветке v1.3.5 из файлов в characters/ используется party_supplies.nats (для Дня рождения Нацуки 1 мая и при привязанности 100+)." size 14 color "#F3E8FF" font "DejaVuSans.ttf"
                            text "• Официальный Outfit Pack v1.3.1 (8 наборов костюмов от RaionArt) уже встроен в игру (custom_outfits/) и откроется автоматически вместе с меню нарядов." size 14 color "#F3E8FF" font "DejaVuSans.ttf"

            else:
                $ _lvl, _lbl, _clr, _pts, _love, _days, _visits = jn_get_hud_stats()
                vbox:
                    spacing 12
                    frame:
                        xfill True
                        padding (14, 12)
                        background "#2F1523"
                        vbox:
                            spacing 6
                            text (u"Отношения с %s: %s (%d/9, %.1f очков)" % (n_name, _lbl, _lvl, _pts)) size 17 color "#FFF0F6" font "DejaVuSans.ttf"
                            text (u"Визитов: %d | Дней вместе: %d | Наборов нарядов: %d" % (_visits, _days, len(jn_outfits.getAllOutfits()) if hasattr(store, "jn_outfits") else 0)) size 15 color "#F9A8D4" font "DejaVuSans.ttf"

                    hbox:
                        spacing 12
                        textbutton ("Шкала отношений в углу: " + ("ВКЛ" if persistent.jn_show_affinity_hud else "ВЫКЛ")):
                            xsize 410
                            ysize 48
                            background "#38182A"
                            hover_background "#9D174D"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action ToggleField(persistent, "jn_show_affinity_hud")

                        textbutton ("Авто-бэкап в Documents: " + ("ВКЛ" if jn_is_ext_backup_enabled() else "ВЫКЛ")):
                            xsize 410
                            ysize 48
                            background "#38182A"
                            hover_background "#9D174D"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action Function(jn_toggle_ext_backup)

                    hbox:
                        spacing 12
                        textbutton "Сделать бэкап сейчас":
                            xsize 410
                            ysize 48
                            background "#38182A"
                            hover_background "#9D174D"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action Function(jn_backup_now)

                        textbutton "Системная клавиатура (RU / EN)":
                            xsize 410
                            ysize 48
                            background "#38182A"
                            hover_background "#9D174D"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action Function(jn_toggle_sys_keyboard)

                    hbox:
                        spacing 12
                        textbutton "Язык: Русский":
                            xsize 410
                            ysize 48
                            background ("#BE185D" if jn_is_ru() else "#38182A")
                            hover_background "#DB2777"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action Function(jn_switch_language, "russian")

                        textbutton "Language: English":
                            xsize 410
                            ysize 48
                            background ("#BE185D" if not jn_is_ru() else "#38182A")
                            hover_background "#DB2777"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action Function(jn_switch_language, "english")

                    frame:
                        xfill True
                        padding (14, 10)
                        background "#28121E"
                        hbox:
                            xfill True
                            spacing 10
                            vbox:
                                spacing 3
                                yalign 0.5
                                text "Кредиты: владелец и автор порта — @Q_Qmod" size 15 color "#FFF0F6" font "DejaVuSans.ttf"
                                text "Телеграм-канал с портами: @frostbyteport (t.me/frostbyteport)" size 14 color "#F9A8D4" font "DejaVuSans.ttf"
                            hbox:
                                spacing 8
                                align (1.0, 0.5)
                                textbutton "@frostbyteport":
                                    background "#BE185D"
                                    hover_background "#DB2777"
                                    padding (12, 8)
                                    text_font "DejaVuSans.ttf"
                                    text_size 15
                                    text_color "#FFFFFF"
                                    action OpenURL("https://t.me/frostbyteport")
                                textbutton "@Q_Qmod":
                                    background "#4D1D37"
                                    hover_background "#752A54"
                                    padding (12, 8)
                                    text_font "DejaVuSans.ttf"
                                    text_size 15
                                    text_color "#FFFFFF"
                                    action OpenURL("https://t.me/Q_Qmod")

init 999 python:
    import time as _jn_time
    _jn_last_persist_sync = [0.0]

    def _jn_periodic_persist_cb():
        now = _jn_time.time()
        if (now - _jn_last_persist_sync[0]) >= 5.0:
            _jn_last_persist_sync[0] = now
            try:
                renpy.persistent.update(False)
            except Exception:
                pass

    if _jn_periodic_persist_cb not in config.periodic_callbacks:
        config.periodic_callbacks.append(_jn_periodic_persist_cb)
    if renpy.android and "jn_android_kb_btn" not in config.overlay_screens:
        config.overlay_screens.append("jn_android_kb_btn")
    if "jn_affinity_hud" not in config.overlay_screens:
        config.overlay_screens.append("jn_affinity_hud")
