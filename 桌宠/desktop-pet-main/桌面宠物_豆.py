# -*- coding: utf-8 -*-
"""口袋小宠 · 桌面宠物 (Python+tkinter)
—— 圆环菜单 / 浮动数值 / 道具场景 / 心情换图 / 本地模型兜底"""
import tkinter as tk
import json, os, sys, random, math, time, platform, threading
import shooter
# ---------- 资源加载：从 data/ 文件夹读取 ----------
BASE_DIR = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')

def _j(*parts):
    with open(os.path.join(DATA_DIR, *parts), encoding='utf-8') as f:
        return json.load(f)

DATA = {
    'pet': {
        'rows':  _j('pet', 'rows.json'),   # 内含 {"rows": [...], "palette": {...}}
        'lie':   _j('pet', 'lie.json'),    # 内含 {"rows": [...], "palette": {...}}
        'sit':   _j('pet', 'sit.json'),    # 内含 {"rows": [...], "palette": {...}}
        'moods': _j('pet', 'moods.json'),  # 内含多个 {"rows": [...], "palette": {...}}
    },
    'props':    _j('props.json'),          # 包含：{"apple": {"rows": [...], "palette": {...}}, ...}
    'scenes':   _j('scenes.json'),         # 包含：{"bed": {"rows": [...], "palette": {...}}, ...}
    'icons':    _j('icons.json'),          # 包含：{"feed": {"rows": [...], "palette": {...}}, ...}
    
    'config':   _j('config.json')
}

TH = DATA['config']['theme']
NAME = DATA['config']['name']
MIC = DATA['config']['mic']

# 提取基础变量，以 rows 哒尺寸为准
_base_rows = DATA['pet']['rows']['rows']
_base_pal = DATA['pet']['rows']['palette']
SCALE = max(2, min(8, round(190 / len(_base_rows))))

PW = len(_base_rows[0]) * SCALE
PH = len(_base_rows) * SCALE
PAD = 62
WINW = PW + PAD * 2
WINH = PH + 96
GROUND = WINH - 26
CX = WINW // 2
PET_BOTTOM = GROUND

_NM=os.path.splitext(os.path.basename(sys.executable if getattr(sys,'frozen',False) else __file__))[0]
SAVE=os.path.join(BASE_DIR,_NM+'_save.json')

# ---------- 图像生成与缓存 ----------
def make_img(rows,pal,scale,flip=False):
    W=len(rows[0]);H=len(rows); img=tk.PhotoImage(width=W*scale,height=H*scale)
    for j,r in enumerate(rows):
        if flip: r=r[::-1]
        x=0
        while x<W:
            ch=r[x]; col=pal.get(ch); x2=x
            while x2<W and r[x2]==ch: x2+=1
            if col: img.put(col, to=(x*scale, j*scale, x2*scale, (j+1)*scale))
            x=x2
    return img

# ---------- 状态持久化 ----------
DEF=dict(food=80,mood=80,energy=80,level=1,exp=0,x=None,y=None,lastSeen=None)
def load():
    try:
        with open(SAVE,encoding='utf-8') as f: return {**DEF,**json.load(f)}
    except: return dict(DEF)
pet=load()
def clamp(v): return max(0,min(100,v))
def save():
    pet['lastSeen']=time.time()
    try:
        with open(SAVE,'w',encoding='utf-8') as f: json.dump(pet,f)
    except: pass
if pet.get('lastSeen'):
    m=min((time.time()-pet['lastSeen'])/60,720)
    pet['food']=clamp(pet['food']-m*0.7);pet['mood']=clamp(pet['mood']-m*0.5);pet['energy']=clamp(pet['energy']-m*0.35)

TRANS = '#ff00ff'
MAC = platform.system() == 'Darwin'
BGKEY = 'systemTransparent' if MAC else TRANS

def set_transparent(win):
    if MAC:
        try: win.wm_attributes('-transparent', True)
        except: pass
    else:
        try: win.wm_attributes('-transparentcolor', TRANS)
        except: pass
    try: win.config(bg=BGKEY)
    except: pass

# ---------- 窗口 ----------
root=tk.Tk(); root.overrideredirect(True); root.attributes('-topmost',True)
set_transparent(root)
SW=root.winfo_screenwidth(); SH=root.winfo_screenheight()
px=pet['x'] if pet['x'] is not None else SW//2
py=pet['y'] if pet['y'] is not None else SH-WINH-60
px=max(0,min(SW-WINW,px)); py=max(0,min(SH-WINH,py))
root.geometry(f'{WINW}x{WINH}+{int(px)}+{int(py)}')
cv=tk.Canvas(root,width=WINW,height=WINH,bg=BGKEY,highlightthickness=0,bd=0); cv.pack()
FONT=('Microsoft YaHei UI',9,'bold'); FONTS=('Microsoft YaHei UI',8,'bold')

IMG = {}

# 基础状态
IMG['base'] = make_img(DATA['pet']['rows']['rows'], DATA['pet']['rows']['palette'], SCALE)
IMG['baseF'] = make_img(DATA['pet']['rows']['rows'], DATA['pet']['rows']['palette'], SCALE, True)
# 躺下状态
IMG['lie'] = make_img(DATA['pet']['lie']['rows'], DATA['pet']['lie']['palette'], SCALE)
# 坐下状态
IMG['sit'] = make_img(DATA['pet']['sit']['rows'], DATA['pet']['sit']['palette'], SCALE)

# 遍历加载所有心情（包含 happy, sad, hungry 等）
for _mk, _mdata in DATA['pet']['moods'].items():
    if isinstance(_mdata, dict) and 'rows' in _mdata:
        IMG[_mk] = make_img(_mdata['rows'], _mdata['palette'], SCALE)
        IMG[_mk + 'F'] = make_img(_mdata['rows'], _mdata['palette'], SCALE, True)

def tile_img(rows, pal, scale, bg):
    W = len(rows[0]); H = len(rows)
    img = tk.PhotoImage(width=W*scale, height=H*scale)
    data = []
    for r in rows:
        cells = []
        for ch in r:
            col = pal.get(ch) or bg # 这里哒 bg 依然是菜单给哒底色
            cells += [col] * scale
        data += ['{' + ' '.join(cells) + '}'] * scale
    img.put(' '.join(data))
    return img

def icon_img(name, scale=2):
    k = f'I_{name}_{scale}'
    if k not in IMG:
        # 纯图标不垫底色，直接用自己哒调色板渲染
        item = DATA['icons'][name]
        IMG[k] = make_img(item['rows'], item['palette'], scale)
    return IMG[k]

def micon(name, scale=2, bg='#ffffff'):
    k = f'M_{name}_{bg}_{scale}'
    if k not in IMG:
        # 如果图标在 icons 里
        if name in DATA['icons']:
            item = DATA['icons'][name]
            IMG[k] = tile_img(item['rows'], item['palette'], scale, bg)
        # 如果道具在 props 里
        elif name in DATA['props']:
            item = DATA['props'][name]
            IMG[k] = tile_img(item['rows'], item['palette'], scale, bg)
    return IMG[k]

def prop_img(name, scale=4):
    k = f'P_{name}_{scale}'
    if k not in IMG:
        item = DATA['props'][name]
        IMG[k] = make_img(item['rows'], item['palette'], scale)
    return IMG[k]

def scene_img(name, scale=4):
    k = f'S_{name}_{scale}'
    if k not in IMG:
        item = DATA['scenes'][name]
        IMG[k] = make_img(item['rows'], item['palette'], scale)
    return IMG[k]

pet_item=cv.create_image(CX,PET_BOTTOM,anchor='s',image=IMG['base'])

# ---------- 浮动数值 / 气泡 ----------
def float_num(text,color,delay=0):
    def go():
        x=CX; y=PET_BOTTOM-PH-12
        sh=cv.create_text(x+1,y+1,text=text,fill='#1a1a1a',font=('Microsoft YaHei UI',13,'bold'))
        it=cv.create_text(x,y,text=text,fill=color,font=('Microsoft YaHei UI',13,'bold'))
        st=[0]
        def step():
            st[0]+=1; cv.move(it,0,-2); cv.move(sh,0,-2)
            if st[0]<30: root.after(40,step)
            else: cv.delete(it); cv.delete(sh)
        step()
    root.after(delay,go)
bubble=None
def say(txt,ms=2200):
    global bubble
    if bubble:
        try: bubble.destroy()
        except: pass
    bubble=tk.Toplevel(root); bubble.overrideredirect(True); bubble.attributes('-topmost',True)
    set_transparent(bubble)
    tk.Label(bubble,text=txt,bg='#11151a',fg='#f3ead9',font=FONT,padx=8,pady=4,wraplength=150,
             justify='center',bd=2,relief='solid').pack()
    bubble.update_idletasks()
    bx=root.winfo_x()+CX-bubble.winfo_width()//2; by=root.winfo_y()+PET_BOTTOM-PH-bubble.winfo_height()-6
    bubble.geometry(f'+{int(bx)}+{int(by)}')
    cur=bubble
    root.after(ms,lambda:(cur.destroy() if cur is bubble else None))

# ---------- 生命值面板 ----------
bars=[]; bars_until=0
def show_bars(sec=5):
    global bars_until; bars_until=time.time()+sec
def draw_bars():
    for it in bars: cv.delete(it)
    bars.clear()
    if time.time()>bars_until: return
    specs=[('饱腹',pet['food'],TH['bar_food']),('心情',pet['mood'],TH['bar_mood']),('精力',pet['energy'],TH['bar_energy'])]
    bw=150; x0=CX-bw//2; y=8
    for lab,val,c in specs:
        bars.append(cv.create_text(x0-2,y+5,text=lab,fill=TH['text'],font=FONTS,anchor='w'))
        bx=x0+34
        bars.append(cv.create_rectangle(bx,y,bx+bw-40,y+10,fill='#11151a',outline=TH['accent_d']))
        w=int((bw-42)*val/100)
        if w>0: bars.append(cv.create_rectangle(bx+1,y+1,bx+1+w,y+9,fill=c,outline=''))
        y+=15

# ---------- 道具 / 场景 ----------
scene_items=[]
def clear_scene():
    for it in scene_items: cv.delete(it)
    scene_items.clear()
def add_scene(name,x,y,scale=4,anchor='s',back=False):
    it=cv.create_image(x,y,anchor=anchor,image=scene_img(name,scale)); scene_items.append(it)
    if back: cv.tag_lower(it,pet_item)
    return it

# 临时情绪（会被事件触发）
overlay_mood = None
overlay_until = 0

def set_overlay(mood_name, duration=3.0):
    """触发一个临时表情，持续 duration 秒"""
    global overlay_mood, overlay_until
    overlay_mood = mood_name
    overlay_until = time.time() + duration

# ---------- 动画状态机 ----------
state='idle'; until=0; facing=1; target=px; t0=time.time(); lie_pos=None; sit_pos=None
def setst(s,d=0):
    global state,until; state=s; until=time.time()+d if d else 0
IDLE=['嘻嘻~','嘻嘻嘟','嘻嘻猫在干啥嘛小事情哒','猫在干嘛','猫呐','咕咪咕咪，如咪如咪','喵喵哒','on浓','泥嚎','泥嚎哒','呱咪哒','嘻嘻嘟','猫~豆！','呱嘻','呱嗷','呱咪哒','喵嗷','嗷咪']
def pick(a): return random.choice(a)

def current_mood():
    global overlay_mood
    now = time.time()
    # 如果当前有临时情绪且还没过期
    if overlay_mood and now < overlay_until:
        return overlay_mood
    """按当前数值返回心情档位，供 tick 选图。"""
    if pet['food'] < 20:   return 'hungry'
    if pet['energy'] < 15: return 'tired'
    if pet['mood'] < 25:   return 'sad'
    if pet['mood'] > 80 and pet['food'] > 50 and pet['energy'] > 50: return 'happy'
    return 'base'

def tick():
    global facing,target
    if getattr(cv, 'in_game', False): # 如果在游戏里，直接跳过动画更新
        root.after(40, tick)
        return
    now=time.time(); tt=now-t0; mood=current_mood(); img=mood; dy=0
    cur=root.winfo_x(); curY=root.winfo_y()
    low=pet['food']<18 or pet['energy']<14
    if state=='idle':
        dy=math.sin(tt*2.2)*2
        if low: setst('sad')
        elif random.random()<0.004: setst('walk'); target=random.randint(0,SW-WINW)
        elif random.random()<0.003: setst('hop',0.5)
        elif random.random()<0.0025: say(pick(IDLE),1500)
    elif state=='walk':
        d=target-cur
        if abs(d)<3: setst('idle')
        else: facing=1 if d>0 else -1; cur+=3*facing
        dy=abs(math.sin(tt*8))*-3
    elif state=='hop':
        dy=-abs(math.sin((until-now)*math.pi/0.5))*16
        if now>until: setst('idle')
    elif state in('happy','eat'):
        img='happy'; dy=-abs(math.sin(tt*9))*6
        if now>until: setst('idle')
    elif state=='sleep':
        img='lie'; dy=math.sin(tt*1.3)*1.5
    elif state=='recline':
        img='sit'; dy=math.sin(tt*1.5)*1.5
        if now>until: clear_scene(); setst('idle')
    elif state=='bath':
        img=mood; dy=math.sin(tt*2)*1.5
        if now>until: clear_scene(); setst('idle')
    elif state=='sad':
        dy=math.sin(tt*1.5)+2
        if not low: setst('idle')
    if state == 'sleep' and lie_pos:
        cv.itemconfig(pet_item,image=IMG['lie']); cv.coords(pet_item,lie_pos[0],lie_pos[1]+int(dy))
    elif state == 'recline' and sit_pos:
        cv.itemconfig(pet_item,image=IMG.get('sit', IMG['base'])); cv.coords(pet_item,sit_pos[0],sit_pos[1]+int(dy))
    else:
        key=img+('F' if facing<0 and img!='lie' else '')
        cv.itemconfig(pet_item,image=IMG.get(key,IMG[img])); cv.coords(pet_item,CX,PET_BOTTOM+int(dy))
    if state=='walk' and cur!=root.winfo_x():
        root.geometry(f'+{int(cur)}+{int(curY)}')
        if menu and menu.winfo_exists(): place_menu()
    draw_bars(); anim_menu(tt)
    root.after(40,tick)

def decay():
    if state=='sleep':
        pet['energy']=clamp(pet['energy']+1.6);pet['food']=clamp(pet['food']-0.1);pet['mood']=clamp(pet['mood']+0.15)
    else:
        pet['food']=clamp(pet['food']-0.1);pet['mood']=clamp(pet['mood']-0.07);pet['energy']=clamp(pet['energy']-0.05)
    save(); root.after(2500,decay)
def gain(n):
    pet['exp']+=n; need=80+pet['level']*40
    if pet['exp']>=need: pet['exp']-=need; pet['level']+=1; setst('happy',1.6); say('嘻嘟嘟升级啦！Lv.%d'%pet['level'],2400)
    save()
def show_delta(f=0,m=0,e=0):
    seq=[]
    if f: seq.append(((('+%d'%f) if f>0 else ('%d'%f))+' 饱腹',TH['d_food']))
    if m: seq.append(((('+%d'%m) if m>0 else ('%d'%m))+' 心情',TH['d_mood']))
    if e: seq.append(((('+%d'%e) if e>0 else ('%d'%e))+' 精力',TH['d_energy']))
    for i,(t,c) in enumerate(seq): float_num(t,c,delay=i*320)

# ---------- 活动数据 ----------
FEED=[('苹果','apple',18,4,0),('饭团','riceball',26,6,3),('蛋糕','cake',14,18,-3),
      ('草莓','strawberry',8,14,0),('饼干','cookie',12,10,1),('牛奶','milk',10,6,8)]
PLAY=[('玩球','ball','ball',16,-12),('抱玩偶','teddy','hold',14,-8),('跳舞','note','dance',18,-14),
      ('吹泡泡','bubbleicon','bubble',13,-6),('放风筝','kite','rise',15,-10),('放虫子','bug','bug',-5,-5),('雷霆战机','shooter','shooter',0,-10)]
REST=[('睡觉','moon','sleep'),('散步','walk','walk'),('晒太阳','sunicon','sun'),('泡澡','bathmini','bath')]
EATSAY=['其香','咕噜噜','onon豆其猪咪','嘻嘻下次带猫赤']; PLAYSAY=['嘻豆就炸莫强','猫豆其解压','呱嘻','猫豆其丸哒很嚎','唬豆不玩啦','嘻豆就炸馍强','onon']

def mouthY(): return PET_BOTTOM-int(PH*0.62)
def bubbles(x,y,n):
    for i in range(n):
        def mk(i=i):
            b=cv.create_text(x-8+random.randint(0,16),y,text='○',fill='#bfe9ff',font=('Arial',11,'bold'))
            s=[0]
            def st():
                s[0]+=1; cv.move(b,0,-2)
                if s[0]<20: root.after(45,st)
                else: cv.delete(b)
            st()
        root.after(i*130,mk)

def do_feed(item):
    clear_scene(); nm,prop,f,m,e=item
    food=cv.create_image(CX, GROUND-6, anchor='s', image=prop_img(prop,4))
    my=mouthY(); steps=[0]
    def fly():
        steps[0]+=1; cur=cv.coords(food); ny=cur[1]-(GROUND-6-my)/12
        cv.coords(food,CX,ny)
        if steps[0]<12: root.after(28,fly)
        else:
            setst('eat',1.5)
            def done():
                cv.delete(food)
                pet['food']=clamp(pet['food']+f);pet['mood']=clamp(pet['mood']+m);pet['energy']=clamp(pet['energy']+e)
                show_delta(f,m,e); say(pick(EATSAY)); gain(6); save()
                # 吃饱啦，变舒服
                set_overlay('comfortable', 4.0) 
            root.after(900,done)
    fly(); hide_menu()

def start_shooter_game():
    # 获取雷霆战机的图片
    ship_img = prop_img('shooter', 3)
    enemy_img = make_img([
        "............",
        "............",
        "oo..oooo..oo",
        "oXXOXXXXOXXo",
        ".oXOXXXXOXo.",
        "..oXXXXXXo..",
        "...oXXXXo...",
        "....oXXo....",
        ".....oo.....",
        "............",
        "............",
        "............"
    ], {
        ".": None, 
        "o": "#FFFFFF", 
        "X": "#0000008E",
        "O": "#5B5B5B"
    }, 2)   
    pet_img = make_img(DATA['pet']['rows']['rows'], DATA['pet']['rows']['palette'], 1)
    done_var = tk.IntVar(root)
    # 启动独立模块
    shooter.run_shooter(
        cv, WINW, WINH, 
        img_ship=ship_img, img_pet=pet_img, img_enemy=enemy_img,
        on_game_over=restore_pet, on_score=lambda s: done_var.set(s)
    )
    root.wait_variable(done_var)
    return done_var.get()

def restore_pet():
    cv.delete("all")
    global pet_item
    pet_item = cv.create_image(CX, PET_BOTTOM, anchor='s', image=IMG['base'])
    cv.bind('<Button-1>',press); cv.bind('<B1-Motion>',motion); cv.bind('<ButtonRelease-1>',release)
    # 解绑空格防止误触
    root.unbind("<space>")
    setst('idle')
    

is_dragging_bug = False

def do_play(item):
    global is_dragging_bug
    clear_scene(); nm,prop,eff,m,e=item
    if pet['energy']<-e: 
        say('豆太累啦…豆先躺躺一会儿'); hide_menu(); return
    setst('happy',2.0); my=mouthY()
    def done():
        pet['mood']=clamp(pet['mood']+m);pet['energy']=clamp(pet['energy']+e);pet['food']=clamp(pet['food']-3)
        show_delta(-3,m,e); 
        say(pick(PLAYSAY)); 
        gain(10); 
        save()
    if eff=='ball':
        b=cv.create_image(CX, my, anchor='c', image=prop_img('ball',4)); s=[0]
        def bnc():
            s[0]+=1; ph=s[0]%16/16; yy=my+abs(math.sin(ph*math.pi))*(GROUND-my-10)
            cv.coords(b,CX,yy)
            if s[0]<64: root.after(30,bnc)
            else: cv.delete(b)
        bnc()
    elif eff=='hold':
        d=cv.create_image(CX+34, my+20, anchor='c', image=prop_img('teddy',4))
        root.after(2100,lambda:cv.delete(d))
    elif eff=='dance':
        for i,s in enumerate(['♪','♫','✨','♬']):
            root.after(i*220,lambda s=s:_note(s))
    elif eff=='bubble':
        bubbles(CX, my, 10)
    elif eff=='bug':
        # 1. 在宠物附近生成虫子
        bx = CX + random.randint(-80, 80)
        by = PET_BOTTOM - random.randint(0, 50)
        bug_item = cv.create_image(bx, by, anchor='center', image=prop_img('bug', 4))
        
        # 2. 虫子存活 30 秒
        def kill_bug():
            try:
                cv.delete(bug_item)
                cv.bind('<Button-1>', press)
                cv.bind('<B1-Motion>', motion)
                cv.bind('<ButtonRelease-1>', release)
                say('唬唬哒...吓死窝啦...', 2000)
            except:
                pass
        root.after(30000, kill_bug) 
        root.after(31000, done) 
        # 3. 拖虫子时使用独立状态，不启动桌宠窗口拖动
        bug_dragging = [False]

        def start_bug_drag(e):
            box = cv.bbox(bug_item)
            if box and box[0] <= e.x <= box[2] and box[1] <= e.y <= box[3]:
                bug_dragging[0] = True
            else:
                press(e)  # 没按中虫子，开始拖桌宠
            return "break"
        def drag_bug(e):
            if bug_dragging[0]:
                cv.coords(bug_item, e.x, e.y)  # 只移动虫子
            else:
                motion(e)  # 虫子没被拖时，移动桌宠
            return "break"
        def drop_bug(e):
            if bug_dragging[0]:
                bug_dragging[0] = False
            else:
                release(e)  # 结束桌宠拖动
            return "break"

        # 4. 虫子出现期间，使用专属鼠标绑定
        cv.bind('<Button-1>', start_bug_drag)
        cv.bind('<B1-Motion>', drag_bug)
        cv.bind('<ButtonRelease-1>', drop_bug)   
        set_overlay('scared', 3.0)
        say('鸭！有虫子！咪>///<', 1500)
        hide_menu()
        return
    
    elif eff == 'shooter':
        hide_menu()
        score = start_shooter_game()
        if score >= 100:
            gain_mood = score // 5
        elif score >= 50:
            gain_mood = score // 10
        else:
            gain_mood = -min(5, score // 5)
        pet['mood'] = clamp(pet['mood'] + gain_mood)
        pet['food'] = clamp(pet['food'] - 3)
        show_delta(-3, gain_mood, -10); 
        say(pick(PLAYSAY)); 
        gain(10+score//20)
        save()
        return

    elif eff=='rise':
        k=cv.create_image(CX, my, anchor='c', image=prop_img('kite',4)); s=[0]
        def ris():
            s[0]+=1; cv.move(k,1,-4)
            if s[0]<40: root.after(30,ris)
            else: cv.delete(k)
        ris()
    root.after(700, done); 
    hide_menu()
def _note(s):
    it=cv.create_text(CX+random.randint(-20,20), mouthY(), text=s, fill=TH['d_food'], font=('Arial',13,'bold')); st=[0]
    def go():
        st[0]+=1; cv.move(it,0,-3)
        if st[0]<18: root.after(40,go)
        else: cv.delete(it)
    go()
sun_after=[None]
def do_rest(item):
    global lie_pos
    nm,prop,eff=item
    if eff=='sleep':
        if state=='sleep': clear_scene(); setst('idle'); say('呼啊~睡醒啦'); hide_menu(); return
        clear_scene()
        add_scene('bed',CX,GROUND,5, back=True)
        add_scene('blanket',CX+6,GROUND-10,5, back=True)
        lie_pos=(CX, GROUND-5); setst('sleep')
        say('豆睡啦！猫晚安~ (再点睡觉叫醒)',2600); gain(4); hide_menu(); return
    if eff=='walk':
        if pet['energy']<6: say('豆其累…'); hide_menu(); return
        clear_scene()
        add_scene('tree',26,GROUND,5,back=True); add_scene('tree',WINW-26,GROUND,4,back=True); add_scene('bush',WINW-58,GROUND,4,back=True)
        setst('walk'); globals()['target']=random.randint(0,SW-WINW); say('豆其猫步哒走')
        root.after(4200,clear_scene)
        pet['mood']=clamp(pet['mood']+12);pet['energy']=clamp(pet['energy']-4);show_delta(0,12,-4)
    elif eff=='sun':
        clear_scene(); add_scene('lounge',CX,GROUND,5,back=True); sit_pos=(CX,GROUND-30); setst('recline',3.4)
        pet['mood']=clamp(pet['mood']+14);pet['energy']=clamp(pet['energy']+6);show_delta(0,14,6); say('嘻嘻其嚎')
    elif eff=='bath':
        clear_scene(); add_scene('tub',CX,GROUND,5, back=True); add_scene('shower',CX+58,GROUND-38,5)
        setst('bath',3.4); bubbles(CX,GROUND-66,12)
        pet['mood']=clamp(pet['mood']+13);pet['energy']=clamp(pet['energy']+4);show_delta(0,13,4); say('豆其洗香香')
        set_overlay('comfortable', 3.0)
        root.after(3600,clear_scene)
    gain(7); save(); hide_menu()

def run_act(cat,nm):
    if cat=='feed':
        for it in FEED:
            if it[0]==nm: do_feed(it); return
    if cat=='play':
        for it in PLAY:
            if it[0]==nm: do_play(it); return
    if cat=='rest':
        for it in REST:
            if it[0]==nm: do_rest(it); return

# ---------- 圆环菜单 ----------
menu=None; mcv=None; hide_id=None; mphase=0
CATS=[('喂食','feed',TH['btnA']),('活动','play',TH['btnB']),('休息','rest',TH['btnA']),('聊天','chat',TH['btnB'])]
MW=120; MH=314
def place_menu():
    if not(menu and menu.winfo_exists()): return
    mx=root.winfo_x()+WINW-PAD-8; my=root.winfo_y()+8
    if mx+MW>SW: mx=root.winfo_x()+PAD-MW+8
    menu.geometry(f'{MW}x{MH}+{int(mx)}+{int(my)}')
def circle(x,y,r,fill,tag):
    mcv.create_oval(x-r,y-r,x+r,y+r,fill=fill,outline=TH['accent_d'],width=3,tags=tag)

def build_menu(cat=None):
    mcv.delete('all')
    if cat is None:
        for i,(lab,key,col) in enumerate(CATS):
            y=46+i*68; x=42
            tag='A|%s'%key
            circle(x,y,26,col,tag)
            mcv.create_image(x,y,image=micon(key,bg=col),tags=tag)
    else:
        items=FEED if cat=='feed' else PLAY if cat=='play' else REST
        circle(40,24,15,'#c9d2d8','back'); mcv.create_text(40,24,text='←',fill='#15201a',font=('Microsoft YaHei UI',13,'bold'),tags='back')
        for i,it in enumerate(items):
            nm=it[0]; prop=it[1]; y=64+i*40; x=42
            col=TH['btnB_l'] if cat!='rest' else TH['btnA_l']
            tag='R|%s|%s'%(nm,cat)
            circle(x,y,18,col,(tag,'scroll'))
            mcv.create_image(x,y,image=micon(prop,bg=col),tags=(tag,'scroll'))
            mcv.create_text(x+27,y+1,text=nm,fill='#ffffff',font=FONTS,anchor='w',tags=(tag,'scroll'))
            mcv.create_text(x+26,y,text=nm,fill='#111111',font=FONTS,anchor='w',tags=(tag,'scroll'))
            
        # 判断是否需要下拉条（内容超过可视区域才显示）
        if 64 + len(items) * 40 > MH:
            mcv.create_rectangle(
                112, SCROLL_TOP, 118, SCROLL_BOTTOM,
                fill="#e0e0e0", outline="#aaaaaa",
                tags="scrollbar_track"
            )
            # 先创建滑块，再按实际列表高度计算它的位置和高度
            mcv.create_rectangle(
                112, SCROLL_TOP, 118, SCROLL_TOP + MIN_THUMB_H,
                fill="#888888", outline="",
                tags="scrollbar_thumb"
            )
            sync_scrollbar()
# 滚动区域
SCROLL_TOP = 52
SCROLL_BOTTOM = MH - 8
MIN_THUMB_H = 24
scroll_drag = {'active': False, 'offset': 0}


def scroll_metrics():
    """返回列表高度、视口高度、滑块高度和最大滚动距离。"""
    bb = mcv.bbox('scroll')
    if not bb:
        return None

    content_h = bb[3] - bb[1]
    view_h = SCROLL_BOTTOM - SCROLL_TOP
    if content_h <= 0 or view_h <= 0:
        return None

    max_offset = max(0, content_h - view_h)
    track_h = view_h
    thumb_h = min(track_h, max(MIN_THUMB_H, track_h * view_h / content_h))
    return bb, view_h, max_offset, track_h, thumb_h


def sync_scrollbar():
    """根据列表当前位置更新滑块的位置和高度。"""
    if not mcv.find_withtag('scrollbar_thumb'):
        return

    info = scroll_metrics()
    if not info:
        return

    bb, view_h, max_offset, track_h, thumb_h = info
    if max_offset == 0:
        ratio = 0
    else:
        ratio = (SCROLL_TOP - bb[1]) / max_offset
        ratio = max(0, min(1, ratio))

    thumb_travel = track_h - thumb_h
    thumb_y = SCROLL_TOP + ratio * thumb_travel
    mcv.coords(
        'scrollbar_thumb',
        112, thumb_y,
        118, thumb_y + thumb_h
    )


def scroll_to_ratio(ratio):
    """按 0～1 的比例滚动列表。"""
    info = scroll_metrics()
    if not info:
        return

    bb, view_h, max_offset, track_h, thumb_h = info
    ratio = max(0, min(1, ratio))

    target_top = SCROLL_TOP - max_offset * ratio
    mcv.move('scroll', 0, target_top - bb[1])
    sync_scrollbar()


def drag_scrollbar(event):
    """拖动滑块时滚动列表。"""
    if not scroll_drag['active']:
        return

    info = scroll_metrics()
    if not info:
        return

    bb, view_h, max_offset, track_h, thumb_h = info
    thumb_travel = track_h - thumb_h
    if thumb_travel <= 0:
        return

    thumb_y = event.y - scroll_drag['offset']
    thumb_y = max(SCROLL_TOP, min(SCROLL_BOTTOM - thumb_h, thumb_y))
    ratio = (thumb_y - SCROLL_TOP) / thumb_travel
    scroll_to_ratio(ratio)


def stop_scrollbar_drag(event=None):
    scroll_drag['active'] = False


def on_wheel(e):
    bb = mcv.bbox('scroll')
    if not bb:
        return

    # Windows / macOS 使用 MouseWheel；Linux 常用 Button-4 / Button-5
    if getattr(e, 'num', None) == 4:
        d = 30
    elif getattr(e, 'num', None) == 5:
        d = -30
    else:
        d = 30 if e.delta > 0 else -30

    top, bottom = bb[1], bb[3]
    if d > 0:
        d = min(d, SCROLL_TOP - top)
    else:
        d = max(d, SCROLL_BOTTOM - bottom)

    if d:
        mcv.move('scroll', 0, d)
        sync_scrollbar()

def on_click(e):
    # 处理滚动条区域的点击
    if e.x >= 110:
        thumb = mcv.bbox('scrollbar_thumb')
        if thumb and SCROLL_TOP <= e.y <= SCROLL_BOTTOM:
            thumb_top, thumb_bottom = thumb[1], thumb[3]

            if thumb_top <= e.y <= thumb_bottom:
                # 点中滑块，记录鼠标在滑块内的偏移，开始拖动
                scroll_drag['active'] = True
                scroll_drag['offset'] = e.y - thumb_top
            else:
                # 点击轨道，令滑块移动到点击位置附近
                info = scroll_metrics()
                if info:
                    _, _, _, track_h, thumb_h = info
                    thumb_travel = track_h - thumb_h
                    if thumb_travel > 0:
                        thumb_y = e.y - thumb_h / 2
                        thumb_y = max(
                            SCROLL_TOP,
                            min(SCROLL_BOTTOM - thumb_h, thumb_y)
                        )
                        ratio = (thumb_y - SCROLL_TOP) / thumb_travel
                        scroll_to_ratio(ratio)
        return

    for it in mcv.find_overlapping(e.x-2,e.y-2,e.x+2,e.y+2):
        for tg in mcv.gettags(it):
            if tg.startswith('A|'):
                if tg[2:]=='chat': open_chat(); hide_menu()
                else: build_menu(tg[2:])
                return
            if tg.startswith('R|'):
                _,nm,cat=tg.split('|'); run_act(cat,nm); return
            if tg=='back': build_menu(None); return
def show_menu():
    global menu,mcv
    if menu and menu.winfo_exists(): return
    menu=tk.Toplevel(root); menu.overrideredirect(True); menu.attributes('-topmost',True)
    set_transparent(menu)
    mcv=tk.Canvas(menu,width=MW,height=MH,bg=BGKEY,highlightthickness=0,bd=0); mcv.pack()
    mcv.bind('<Button-1>',on_click); mcv.bind('<MouseWheel>',on_wheel)
    mcv.bind('<B1-Motion>', drag_scrollbar)
    mcv.bind('<ButtonRelease-1>', stop_scrollbar_drag)
    menu.bind('<Enter>',lambda e:cancel_hide()); menu.bind('<Leave>',lambda e:sched_hide())
    place_menu(); build_menu(None)
def hide_menu():
    global menu
    if menu and menu.winfo_exists(): menu.destroy()
    menu=None
def sched_hide():
    global hide_id; cancel_hide(); hide_id=root.after(500,hide_menu)
def cancel_hide():
    global hide_id
    if hide_id:
        try: root.after_cancel(hide_id)
        except: pass
        hide_id=None
last_bob=[0]
def anim_menu(tt):
    if menu and menu.winfo_exists():
        nb=int(math.sin(tt*2.5)*3)
        if nb!=last_bob[0]:
            mcv.move('all',0,nb-last_bob[0]); last_bob[0]=nb

# ---------- 聊天规则 ----------
def reply(s):
    s = s.lower()
    def has(*k): return any(w in s for w in k)
    # 规则表： (基础分, 关键词列表, 回复池, 副作用)
    # 分数含义：强意图/长词给高分，单字呼唤给低分兜底
    RULES = [
        # ---- 强意图 / 长词 ----
        (100, ['我爱你', '窝爱泥'], [
            '嘻嘻嘻（打滚）窝也最喜欢猫猫啦！猫豆其豹豹亲亲！',
            '猫猫我爱泥……',
            '猫猫窝也爱泥'
        ], ('happy', 4.0)),

        (95, ['抱抱', '豹豹', '亲亲', '啾咪', '啾咪哒'], [
            '猫豆其豹豹亲亲！',
            '猫豆其豹亲！',
            '豆豹豹，猫其宝宝',
            '猫猫泥其可爱，猫豆永远在一起哦！'
        ], ('happy', 4.0)),

        (90, ['笨蛋', '坏蛋', '讨厌', '走开', '滚'], [
            '唬唬哒！豆其虎皮哒赤猫屁>///<哼唧！',
            '哼哼哒！唬唬唬唬唬！再说一遍试试！'
        ], ('angry', 4.0)),

        (90, ['豆饿', '豆其饿', '豆饿啦', '饿'], [
            '豆嚎饿，其想赤小火焰',
            '豆其饭！',
            '（摸摸肚子）咕嘟嘟，豆其饿晕啦咪呜……'
        ], ('hungry', 4.0)),

        (85, ['大狗', '豆其怕', '大狗嚼', '大狗bark'], [
                    '咪咋咪柿大狗，豆其怕！',
                    '咪其大狗！豆其保护猫',
                    '咪豆其怕大狗嚼……'
                ], ('scared', 4.0)),

        (85, ['豆睡', '豆嚎困', '困', '累'], [
            '困死哒，豆其只想在床上躺炸~',
            '豆睡啦(´-ωก`)', '豆其熬穿啦',
            '豆好困(๑ᵕ⌓ᵕ̤)', '豆嚎困٩(๑´0`๑)۶', '豆要睡啦',
            '豆其睡(¦3[▓▓] ', '豆其睡睡(¦3[▓▓] ', '豆困死啦',
            '呜呜哒豆其紧张，要是考砸了豆就不活啦（捂脸）'
        ], ('tired', 4.0)),

        (80, ['在干什么', '在干啥嘛', '在干啥咪小事情', '豆呐'], [
            '唬豆其图书馆',
            '豆其图书馆看文献哒虎皮……',
            '唬豆其上课',
            '唬豆其课',
            '豆其课！猫在干嘛呐',
            '嘻豆在和小邓丸', '嘻豆在和小李小邓他们丸', '嘻豆在和马花丸',
            '豆在外面呐'
        ], None),

        (75, ['其玩', '豆无聊', '陪猫', '一起丸'], [
            '豆其不想打游戏啦，豆其今天只洛克啦一回唬！',
            '猫豆其丸roblox！呱嗷', '猫豆其嘻嘟嘟丸',
            '唬豆其不想和猫猫丸麦块'
        ], None),

        (70, ['想你', '想泥'], [
            '想猫啦！', '咪呜~豆想猫啦',
            '猫~豆想猫啦'
        ], ('comfortable', 3.0)),

        (65, ['我的名字', '谁', '你叫', '我其猫', '我是猫'], [
            '嘻嘻我其豆！呱嗷',
            '窝其美萌哒豆（得意）豆其美萌嘛^~^?'
        ], None),

        (60, ['我是', '我叫'], [
            '我其豆！', '嘻嘟嘟我其豆！',
            '猫~豆想猫啦'
        ], None),

        (55, ['泥嚎呀', '泥嚎', '你好呀', 'hello', '豆枣上嚎'], [
            '早上嚎', '猫枣', '泥嚎哒', 'on浓哒', 'on浓'
        ], ('happy', 1.0)),

        # ---- 最低优先级：单字呼唤，兜底 ----
        (10, ['豆豆', '豆泥', '小咪', '咪', '豆'], [
            '（开心地甩甩尾巴）猫猫！窝在哒！咋咪啦？',
            '（凑过来蹭蹭）哼唧，泥叫窝干嘛哒？是不是想咪啦~',
            '（歪头）猫呐？猫猫不见啦猫呐？猫~',
            '（猫步）豆在哒！豆豆在炸！豆来啦'
        ], None),
    ]

    best_score = -1
    best_pool = None
    best_side = None

    for base, kws, pool, side in RULES:
        hit = [w for w in kws if w in s]
        if not hit:
            continue
        # 命中词越长，加权越强：单字只加基础分，长词显著提高
        weighted = base + max(len(w) for w in hit) * 2
        if weighted > best_score:
            best_score = weighted
            best_pool = pool
            best_side = side

    if best_pool is None:
        return None   # 没命中任何规则 → 交给本地模型兜底

    if best_side:
        set_overlay(*best_side)
    return pick(best_pool)

# ==========================================
# 从 LOCAL_MODEL_URL 开始，替换到 ask_local_model 结束
# ==========================================

# 模型缓存目录
STEM_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))
MODEL_CACHE_DIR = os.path.join(STEM_DIR, "model_cache")
os.makedirs(MODEL_CACHE_DIR, exist_ok=True)

local_llm_pipeline = None
is_model_loading = False

chat_inner = None
chat_canvas = None

def add_chat_msg(who, m):
    global chat_inner, chat_canvas
    if not chat_inner or not chat_canvas: 
        print("[LOG-UI]  拦截: chat_inner 或 chat_canvas 为 None", flush=True)
        return
    
    try:
        if not chat_inner.winfo_exists(): 
            print("[LOG-UI]  拦截: chat_inner 已被销毁", flush=True)
            return
    except tk.TclError:
        return

    print(f"[LOG-UI]  正在渲染消息: {m}", flush=True)
    
    # 下面是你原本的代码：
    row=tk.Frame(chat_inner,bg='#0e1116'); row.pack(fill='x',padx=8,pady=4)
    if who=='pet':
        a=tk.Canvas(row,width=30,height=30,bg=TH['accent_d'],highlightthickness=1,highlightbackground=TH['accent']); a.create_image(15,15,image=IMG['avatar']); a.pack(side='left',padx=(0,5))
        tk.Label(row,text=m,bg='#222a23',fg='#f3ead9',font=FONTS,wraplength=175,justify='left',padx=9,pady=6).pack(side='left')
    else:
        tk.Label(row,text='\U0001F642',bg='#0e1116',font=('Segoe UI Emoji',13)).pack(side='right',padx=(5,0))
        tk.Label(row,text=m,bg=TH['user_bubble'],fg=TH['user_fg'],font=FONTS,wraplength=175,justify='left',padx=9,pady=6).pack(side='right')
    chat_canvas.update_idletasks(); chat_canvas.yview_moveto(1)

def init_huggingface_model():
    global local_llm_pipeline, is_model_loading
    if local_llm_pipeline is not None or is_model_loading:
        return
    
    is_model_loading = True
    model_id = "Qwen/Qwen2.5-0.5B-Instruct"
    
    try:
        from transformers import pipeline, logging as hf_logging
        hf_logging.set_verbosity_error()

        # 核心修复：检查真正的模型权重文件是否存在
        # HuggingFace 下载大模型，核心文件是 model.safetensors 或 pytorch_model.bin
        weights_path1 = os.path.join(MODEL_CACHE_DIR, "model.safetensors")
        weights_path2 = os.path.join(MODEL_CACHE_DIR, "pytorch_model.bin")
        
        model_path = MODEL_CACHE_DIR
        
        if os.path.exists(weights_path1) or os.path.exists(weights_path2):
            print("===== 检测到本地已有模型权重，直接跳过下载！=====")
        else:
            print("===== 本地无模型权重，开始下载... =====")
            from huggingface_hub import snapshot_download
            
            try:
                print("尝试从 HuggingFace 官方源下载...")
                snapshot_download(
                    repo_id=model_id, 
                    local_dir=MODEL_CACHE_DIR,
                    etag_timeout=5
                )
                print("===== 官方源下载成功！=====")
            except Exception as e:
                print(f"官方源超时/失败 ({e})，切换国内镜像...")
                os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
                snapshot_download(
                    repo_id=model_id, 
                    local_dir=MODEL_CACHE_DIR
                )
                print("===== 镜像源下载成功！=====")

        print("===== 正在将模型加载到内存，请稍候... =====")
        local_llm_pipeline = pipeline(
            "text-generation",
            model=model_path,
            device="cpu"
        )
        print("===== 模型加载完毕！=====")
    except Exception as e:
        print("模型彻底加载失败:", e)
    finally:
        is_model_loading = False

def ask_local_model(text):
    global local_llm_pipeline, is_model_loading
    print(f"\n[LOG-ASK] 1. 收到聊天请求: {text}", flush=True)
    print(f"[LOG-ASK] 2. 当前 pipeline 状态: {'已加载' if local_llm_pipeline else '未加载'}, is_loading: {is_model_loading}", flush=True)
    # 如果模型还没加载好，直接走兜底台词，绝不阻塞
    if local_llm_pipeline is None:
        print("[LOG-ASK] 拦截: pipeline 为 None，走兜底台词", flush=True)
        ans = pick(['咕嘟嘟，豆其咪听懂',
                    '唬猫讲哒太深奥啦，豆其咪听懂',
                    '豆其听唔明哒','嘻猫其强其深度',
                    '哼唧，泥说哒炸些豆其要思烤',
                    '唬猫其问AI啵，豆脑呱其藤',
                    '唬猫其问小李啵，豆脑呱其藤'])
        def display_fallback():
            print(f"[LOG-ASK] 兜底台词准备展示: {ans}", flush=True)
            add_chat_msg('pet', ans)
            say(ans, 2800)
        root.after(0, display_fallback)
        return

    print("[LOG-ASK] 3. 开始构建 prompt 并请求模型生成...", flush=True)
    try:
        system_prompt = (
            "你是豆豆猫，一只女性狸花猫，男朋友叫笃笃猫（三花猫）。你们是香港浸会大学大二学生，你是宗哲系的，喜欢齐泽克、上野千鹤子，是INFP。你是天津滨海人。你最喜欢画画，爱看日漫和MyGO，网名叫松野云松。你极度依赖笃笃猫。\n"
            "【语言风格要求】：\n"
            "1. 必须将'这'说成'炸'，'个'说成'噶'，'没'说成'咪'，'的/地'说成'哒'，'绝对'说成'绝咪'。\n"
            "2. '你好'说'泥嚎'，'你们'说'泥们'，'我们'说'窝们'，'这是'说'芝士'。\n"
            "3. 自称用'窝'或'咪'，称呼对方用'泥'。\n"
            "4. 生气时说'哼哼哒''唬唬哒''哼嘟''哼唧'；卖萌/伤心时说'喵喵哒''咪咪哒'。\n"
            "5. 可以适当加括号表示动作或心理活动，比如（蹭蹭）、（开心地画画）。\n"
            "【极其重要】：你的回复必须非常简短，绝不能超过30个字！像日常微信聊天一样，直接说话，不要长篇大论。\n"
        )
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text}
        ]
        import time
        t0 = time.time()
        
        print("[LOG-ASK] 4. 调用 pipeline() 中（模型正在思考，可能会卡一下）...", flush=True)
        outputs = local_llm_pipeline(
            messages,
            max_new_tokens=50,
            temperature=0.7,
            do_sample=True,
            pad_token_id=local_llm_pipeline.tokenizer.eos_token_id
        )
        print(f"[LOG-ASK] 5. 模型生成完毕！耗时 {time.time()-t0:.2f} 秒。", flush=True)
        ans = outputs[0]["generated_text"][-1]["content"].strip()
        print(f"[LOG-ASK] 6. 原始输出内容: 【{ans}】", flush=True)
    except Exception as e:
        print(f"[LOG-ASK]  生成失败，异常信息: {e}", flush=True)
        import traceback
        traceback.print_exc()
        ans = None
        
    if not ans:
        print("[LOG-ASK]  7. 解析结果为空，回退到兜底台词", flush=True)
        ans = pick(['咕嘟嘟，豆其咪听懂',
                    '唬猫讲哒太深奥啦，豆其咪听懂',
                    '豆其听唔明哒','嘻猫其强其深度',
                    '哼唧，泥说哒炸些豆其要思烤',
                    '唬猫其问AI啵，豆脑呱其藤',
                    '唬猫其问小李啵，豆脑呱其藤'])
    
    def display():
        print(f"[LOG-ASK] 8. 准备将回复渲染到 UI: 【{ans}】", flush=True)
        add_chat_msg('pet', ans)
        short = ans if len(ans) <= 30 else ans[:30] + '…'
        say(short, 2800)
        print("[LOG-ASK] 9. UI 渲染完成。", flush=True)
    
    root.after(0, display)

chat=None
def open_chat():
    global chat, chat_inner, chat_canvas
    if chat and chat.winfo_exists(): chat.lift(); return
    if 'avatar' not in IMG: IMG['avatar']=make_img(DATA['pet']['rows']['rows'], DATA['pet']['rows']['palette'], 1)
    chat=tk.Toplevel(root); chat.attributes('-topmost',True); chat.overrideredirect(True)
    chat.config(bg='#12161b',highlightthickness=3,highlightbackground=TH['accent'])
    CW,CH=300,360
    cx0=root.winfo_x()+WINW+8
    if cx0+CW>SW: cx0=root.winfo_x()-CW-8
    cx0=max(0,min(SW-CW,cx0)); cy0=max(0,min(SH-CH,root.winfo_y()))
    chat.geometry('%dx%d+%d+%d'%(CW,CH,int(cx0),int(cy0)))
    hd=tk.Frame(chat,bg=TH['header'],height=48); hd.pack(fill='x'); hd.pack_propagate(False)
    av=tk.Canvas(hd,width=34,height=34,bg=TH['accent_d'],highlightthickness=0); av.pack(side='left',padx=8,pady=7); av.create_image(17,17,image=IMG['avatar'])
    
    # --- 聊天框拖动逻辑 ---
    drag_chat = {'x': 0, 'y': 0}
    def start_drag(e):
        drag_chat['x'] = e.x_root - chat.winfo_x()
        drag_chat['y'] = e.y_root - chat.winfo_y()
    def on_drag(e):
        nx = e.x_root - drag_chat['x']
        ny = e.y_root - drag_chat['y']
        chat.geometry(f"+{nx}+{ny}")
        
    # 绑定到头部 Frame 和它的子组件（头像）
    hd.bind("<Button-1>", start_drag)
    hd.bind("<B1-Motion>", on_drag)
    av.bind("<Button-1>", start_drag)
    av.bind("<B1-Motion>", on_drag)
    # ---------------------
    
    info=tk.Frame(hd,bg=TH['header']); info.pack(side='left',fill='y',pady=7)
    tk.Label(info,text=NAME,bg=TH['header'],fg=TH['header_fg'],font=('Microsoft YaHei UI',11,'bold')).pack(anchor='w')
    stt='豆嚎饿…' if pet['food']<25 else ('豆困啦~' if pet['energy']<25 else '豆其和猫聊骚')
    tk.Label(info,text=stt,bg=TH['header'],fg=TH['header_fg2'],font=('Microsoft YaHei UI',6,'bold')).pack(anchor='w')
    tk.Button(hd,text='\u2715',command=chat.destroy,bg=TH['header'],fg=TH['header_fg'],relief='flat',bd=0,activebackground=TH['header_d'],font=('Microsoft YaHei UI',13,'bold')).pack(side='right',padx=8)
    mid=tk.Frame(chat,bg='#0e1116'); mid.pack(fill='both',expand=True)
    mcanvas=tk.Canvas(mid,bg='#0e1116',highlightthickness=0); sb=tk.Scrollbar(mid,command=mcanvas.yview)
    inner=tk.Frame(mcanvas,bg='#0e1116'); mcanvas.configure(yscrollcommand=sb.set)
    sb.pack(side='right',fill='y'); mcanvas.pack(side='left',fill='both',expand=True)
    win=mcanvas.create_window((0,0),window=inner,anchor='nw')
    inner.bind('<Configure>',lambda e:mcanvas.configure(scrollregion=mcanvas.bbox('all')))
    mcanvas.bind('<Configure>',lambda e:mcanvas.itemconfig(win,width=e.width))
    
    chat_inner = inner
    chat_canvas = mcanvas
    def add(who,m):
        row=tk.Frame(inner,bg='#0e1116'); row.pack(fill='x',padx=8,pady=4)
        if who=='pet':
            a=tk.Canvas(row,width=30,height=30,bg=TH['accent_d'],highlightthickness=1,highlightbackground=TH['accent']); a.create_image(15,15,image=IMG['avatar']); a.pack(side='left',padx=(0,5))
            tk.Label(row,text=m,bg='#222a23',fg='#f3ead9',font=FONTS,wraplength=175,justify='left',padx=9,pady=6).pack(side='left')
        else:
            tk.Label(row,text='\U0001F642',bg='#0e1116',font=('Segoe UI Emoji',13)).pack(side='right',padx=(5,0))
            tk.Label(row,text=m,bg=TH['user_bubble'],fg=TH['user_fg'],font=FONTS,wraplength=175,justify='left',padx=9,pady=6).pack(side='right')
        mcanvas.update_idletasks(); mcanvas.yview_moveto(1)
    add('pet','嘻嘻嘻~豆其蹭猫哒聊天 (\u25cd\u2022\u1d17\u2022\u25cd)')
    bar=tk.Frame(chat,bg='#161b20'); bar.pack(fill='x')
    ent=tk.Entry(bar,bg='#0e1116',fg='#f3ead9',insertbackground='#fff',font=FONTS,relief='flat'); ent.pack(side='left',fill='x',expand=True,ipady=6,padx=8,pady=8)
    def send(e=None):
        v=ent.get().strip()
        if not v: return
        ent.delete(0,'end'); add('me',v)
        r = reply(v)
        if r is not None:
            root.after(350, lambda: (add('pet', r), say(r, 2800)))
        else:
            add('pet', '豆其想一想…')
            threading.Thread(target=ask_local_model, args=(v,), daemon=True).start()
        pet['mood']=clamp(pet['mood']+5); gain(4); save()
    ent.bind('<Return>',send)
    tk.Button(bar,text='发送',command=send,bg=TH['accent'],fg=TH['header_fg'],relief='flat',font=FONT,padx=8).pack(side='right',padx=8,pady=8)
    ent.focus_set()

# ---------- 交互 ----------
cv.bind('<Enter>',lambda e:(cancel_hide(),show_menu())); cv.bind('<Leave>',lambda e:sched_hide())
drag=dict(on=False,mx=0,my=0,moved=False)
def press(e): drag.update(on=True,mx=e.x_root,my=e.y_root,moved=False)
def motion(e):
    if not drag['on']: return
    dx=e.x_root-drag['mx']; dy=e.y_root-drag['my']
    if abs(dx)+abs(dy)>3: drag['moved']=True
    root.geometry(f'+{root.winfo_x()+dx}+{root.winfo_y()+dy}'); drag.update(mx=e.x_root,my=e.y_root)
    if menu and menu.winfo_exists(): place_menu()
def release(e):
    drag['on']=False
    if not drag['moved']:
        if state=='sleep': clear_scene(); setst('idle'); say('唬！豆在睡睡呐')
        else: setst('happy',0.9); pet['mood']=clamp(pet['mood']+2); say(pick(['嘻嘻~','on浓','泥嚎','豆其捏一噶猫头']),1300)
    pet['x']=root.winfo_x(); pet['y']=root.winfo_y(); save()

cv.bind('<Button-1>',press); cv.bind('<B1-Motion>',motion); cv.bind('<ButtonRelease-1>',release)
rmenu=tk.Menu(root,tearoff=0)
rmenu.add_command(label='和我互动',command=lambda:(cancel_hide(),show_menu()))
rmenu.add_command(label='查看生命值',command=lambda:show_bars(6))
rmenu.add_command(label='重置状态',command=lambda:(pet.update(food=80,mood=80,energy=80),save()))
rmenu.add_separator(); rmenu.add_command(label='退出',command=lambda:(save(),root.destroy()))
cv.bind('<Button-3>',lambda e:rmenu.tk_popup(e.x_root,e.y_root))

threading.Thread(target=init_huggingface_model, daemon=True).start()
tick(); decay(); say('我来到桌面啦~把鼠标移到我身上✨',3000)
root.mainloop()