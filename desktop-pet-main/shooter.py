# -*- coding: utf-8 -*-
import tkinter as tk
import random

# 防止 Tkinter 把图片当成垃圾回收掉
_GLOBAL_IMG_CACHE = []

def run_shooter(cv, WINW, WINH, img_ship, img_pet, img_enemy, on_game_over, on_score=None):
    """
    独立的雷霆战机模块（增加玩家血量与无敌闪烁版）
    """
    cv.in_game = True   # 冻结主程序
    cv.delete("all")
    global _GLOBAL_IMG_CACHE
    _GLOBAL_IMG_CACHE = [img_ship, img_pet, img_enemy] # 锁住图片不被销毁

    cv.delete("all")
    cv.create_rectangle(0, 0, WINW, WINH, fill="#111111", outline="", tags="bg")
    
    stars = []
    for _ in range(40):
        x, y = random.randint(0, WINW), random.randint(0, WINH)
        stars.append(cv.create_oval(x, y, x+2, y+2, fill="white", outline="", tags="star"))
        
    player_ship = cv.create_image(WINW//2, WINH-60, image=img_ship, tags="ship")
    player_pet = cv.create_image(WINW//2, WINH-95, image=img_pet, tags="pet_on_ship")
    
    bullets = []
    enemies = []
    score = 0
    player_hp = 5        # 玩家初始血量
    invincible_time = 0  # 无敌倒计时（帧数）
    
    def drag_ship(e):
        if player_hp <= 0: return
        nx = max(30, min(WINW - 30, e.x))
        ny = max(30, min(WINH - 30, e.y))
        cv.coords(player_ship, nx, ny)
        cv.coords(player_pet, nx, ny - 35)
        
    def shoot(e):
        if player_hp <= 0: return
        pos = cv.coords(player_ship)
        b = cv.create_oval(pos[0]-2, pos[1]-20, pos[0]+2, pos[1]-10, fill="yellow", outline="", tags="bullet")
        bullets.append(b)

    shooting = [False]

    def auto_shoot():
        if not shooting[0] or player_hp <= 0:
            return
        shoot(None)
        cv.after(180, auto_shoot)

    def start_shoot(e):
        if not shooting[0]:
            shooting[0] = True
            auto_shoot()

    def stop_shoot(e):
        shooting[0] = False

    # 在函数里新增移动函数
    def move_left(e):
        if player_hp <= 0: return
        pos = cv.coords(player_ship)
        nx = max(30, pos[0] - 20)
        cv.coords(player_ship, nx, pos[1])
        cv.coords(player_pet, nx, pos[1] - 35)

    def move_right(e):
        if player_hp <= 0: return
        pos = cv.coords(player_ship)
        nx = min(WINW - 30, pos[0] + 20)
        cv.coords(player_ship, nx, pos[1])
        cv.coords(player_pet, nx, pos[1] - 35)

    def move_up(e):
        if player_hp <= 0: return
        pos = cv.coords(player_ship)
        ny = max(30, pos[1] - 20)
        cv.coords(player_ship, pos[0], ny)
        cv.coords(player_pet, pos[0], ny - 35)

    def move_down(e):
        if player_hp <= 0: return
        pos = cv.coords(player_ship)
        ny = min(WINH - 30, pos[1] + 20)
        cv.coords(player_ship, pos[0], ny)
        cv.coords(player_pet, pos[0], ny - 35)

    def game_loop():
        nonlocal score, player_hp, invincible_time
        
        # 游戏结束直接停止循环
        if player_hp <= 0: return

        # 处理无敌闪烁效果
        if invincible_time > 0:
            invincible_time -= 1
            if invincible_time % 10 < 5:
                cv.itemconfig(player_ship, state='hidden')
                cv.itemconfig(player_pet, state='hidden')
            else:
                cv.itemconfig(player_ship, state='normal')
                cv.itemconfig(player_pet, state='normal')
        else:
            cv.itemconfig(player_ship, state='normal')
            cv.itemconfig(player_pet, state='normal')

        # 星星下落
        for star in stars:
            cv.move(star, 0, 5)
            if cv.coords(star)[1] > WINH: 
                nx, ny = random.randint(0, WINW), 0
                cv.coords(star, nx, ny, nx+2, ny+2)
                
        # 生成敌机
        if random.random() < 0.06:
            ex = random.randint(20, WINW-20)
            e = cv.create_image(ex, -20, image=img_enemy, tags="enemy")
            enemies.append(e)
                
        # 子弹移动与击毁判断
        for b in bullets[:]:
            cv.move(b, 0, -15)
            pos = cv.coords(b)
            if pos[1] < 0:
                cv.delete(b); bullets.remove(b); continue
            for e in enemies[:]:
                b_box = cv.bbox(b)
                e_box = cv.bbox(e)
                if b_box and e_box and not (
                    b_box[2] < e_box[0] or b_box[0] > e_box[2] or
                    b_box[3] < e_box[1] or b_box[1] > e_box[3]):
                    cv.delete(b); bullets.remove(b)
                    cv.delete(e); enemies.remove(e)
                    score += 10
                    break
                    
        # 敌机移动与撞击玩家
        for e in enemies[:]:
            cv.move(e, 0, 8)
            pos = cv.coords(e)
            if pos[1] > WINH:
                cv.delete(e); enemies.remove(e); continue
                
            ppos = cv.coords(player_ship)
            # 判断碰撞
            if abs(pos[0] - ppos[0]) < 20 and abs(pos[1] - ppos[1]) < 20:
                cv.delete(e); enemies.remove(e) # 虫子自爆
                
                # 如果没有无敌，就扣血并进入无敌状态
                if invincible_time <= 0:
                    player_hp -= 1
                    invincible_time = 60 # 60帧 = 约 2 秒无敌
                    
                    if player_hp <= 0:
                        end_game()
                        return
                
        # 更新 UI 信息
        cv.delete("score_disp")
        cv.create_text(60, 20, text=f"得分: {score}", fill="white", font=("Microsoft YaHei UI", 12, "bold"), tags="score_disp")
        
        cv.delete("hp_disp")
        cv.create_text(WINW-60, 20, text=f"HP: {player_hp}", fill="#ff4444", font=("Microsoft YaHei UI", 12, "bold"), tags="hp_disp")
        
        cv.after(30, game_loop)
        
    def end_game(event=None):
        if not getattr(cv, 'in_game', False):
            return
        shooting[0] = False
        cv.in_game = False # 主程序解冻
        cv.unbind("<B1-Motion>")
        cv.unbind("<ButtonRelease-1>")
        top = cv.winfo_toplevel()
        top.unbind("<space>")
        top.unbind("<KeyRelease-space>")
        top.unbind("<Left>")
        top.unbind("<Right>")
        top.unbind("<Up>")
        top.unbind("<Down>")
        top.unbind("<Escape>")
        cv.delete("all")
        # 根据得分决定结束语
        if score >= 100:
            end_text = f"游戏结束\n得分: {score}\n豆其就炸馍强！猫猫快夸咪！"
        elif score >= 50:
            end_text = f"游戏结束\n得分: {score}\n嘻嘻，豆其还可以啦~"
        else:
            end_text = f"游戏结束\n得分: {score}\n呜呜哒其噶，豆其被虫子打败辣..."

        cv.create_text(WINW//2, WINH//2, text=end_text, fill="white", font=("Microsoft YaHei UI", 14, "bold"), justify="center")
        cv.after(2500, on_game_over)
        if on_score:
            cv.after(2500, lambda: on_score(score))

    def do_nothing(e): pass
    cv.bind("<B1-Motion>", drag_ship)
    cv.bind("<ButtonRelease-1>", do_nothing)
    
    top = cv.winfo_toplevel()
    top = cv.winfo_toplevel()
    top.bind("<KeyPress-space>", start_shoot)
    top.bind("<KeyRelease-space>", stop_shoot)
    top.bind("<Left>", move_left)
    top.bind("<Right>", move_right)
    top.bind("<Up>", move_up)
    top.bind("<Down>", move_down)
    top.bind("<Escape>", end_game)
    top.focus_force()

    
    game_loop()