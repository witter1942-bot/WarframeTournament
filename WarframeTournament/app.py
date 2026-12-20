import os, sys, json, random, sqlite3, shutil
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser, simpledialog

APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DB_PATH = APP_DIR / "data" / "tournament.db"
IMG_DIR = APP_DIR / "images"
SAVE_DIR = APP_DIR / "saves"
for p in (DB_PATH.parent, IMG_DIR, SAVE_DIR):
    p.mkdir(parents=True, exist_ok=True)

SLOTS = ["워프레임", "주무기", "보조무기", "근접무기"]
PRESETS = [2, 4, 8, 16, 32, 64, 128]

class Store:
    def __init__(self):
        self.db = sqlite3.connect(DB_PATH)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS items(
          id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
          family TEXT NOT NULL DEFAULT '', variant TEXT NOT NULL DEFAULT '',
          image TEXT NOT NULL DEFAULT '', slot_cost INTEGER NOT NULL DEFAULT 1,
          active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS tournaments(
          id INTEGER PRIMARY KEY, name TEXT NOT NULL, size INTEGER NOT NULL,
          layout TEXT NOT NULL, duplicate_allowed INTEGER NOT NULL,
          enabled_slots TEXT NOT NULL, teams_json TEXT NOT NULL,
          results_json TEXT NOT NULL DEFAULT '{}', updated TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS tiers(
          id INTEGER PRIMARY KEY, name TEXT NOT NULL, tiers_json TEXT NOT NULL,
          items_json TEXT NOT NULL DEFAULT '[]', updated TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
        self.db.commit()

    def items(self, category=None, family=None):
        q, a = "SELECT * FROM items WHERE active=1", []
        if category:
            q += " AND category=?"; a.append(category)
        if family:
            q += " AND family=?"; a.append(family)
        return self.db.execute(q+" ORDER BY family,name", a).fetchall()

    def save_item(self, item_id, name, category, family, variant, image, slot_cost):
        if item_id:
            self.db.execute("""UPDATE items SET name=?,category=?,family=?,variant=?,image=?,slot_cost=? WHERE id=?""",
                            (name,category,family,variant,image,slot_cost,item_id))
        else:
            self.db.execute("""INSERT INTO items(name,category,family,variant,image,slot_cost) VALUES(?,?,?,?,?,?)""",
                            (name,category,family,variant,image,slot_cost))
        self.db.commit()

    def close(self): self.db.close()

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Warframe Tournament")
        self.geometry("1180x780")
        self.minsize(950, 650)
        self.store = Store()
        self.teams = []
        self.tier_items = []
        self.tier_defs = [{"name":"S","color":"#e45b5b"},{"name":"A","color":"#e69a45"},
                          {"name":"B","color":"#d4bd45"},{"name":"C","color":"#65a47a"},
                          {"name":"D","color":"#6593c8"}]
        self.enabled = {s:tk.BooleanVar(value=True) for s in SLOTS}
        self.duplicate = tk.BooleanVar(value=True)
        self.size_var = tk.StringVar(value="8")
        self.layout_var = tk.StringVar(value="중앙 결승형")
        self.status = tk.StringVar(value="오프라인 모드")
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _build(self):
        top = ttk.Frame(self, padding=10); top.pack(fill="x")
        ttk.Label(top,text="WARFRAME TOURNAMENT",font=("Segoe UI",18,"bold")).pack(side="left")
        ttk.Label(top,textvariable=self.status).pack(side="right")
        self.nb = ttk.Notebook(self); self.nb.pack(fill="both",expand=True,padx=10,pady=5)
        self.tab_t = ttk.Frame(self.nb); self.tab_tier = ttk.Frame(self.nb); self.tab_db = ttk.Frame(self.nb)
        self.nb.add(self.tab_t,text="토너먼트"); self.nb.add(self.tab_tier,text="티어표"); self.nb.add(self.tab_db,text="데이터베이스 관리")
        self._build_tournament(); self._build_tiers(); self._build_db()

    def _build_tournament(self):
        f=self.tab_t
        cfg=ttk.LabelFrame(f,text="토너먼트 설정",padding=8); cfg.pack(fill="x",padx=8,pady=8)
        ttk.Label(cfg,text="참가 팀 수").grid(row=0,column=0,sticky="w")
        cb=ttk.Combobox(cfg,textvariable=self.size_var,values=[str(x) for x in PRESETS]+["사용자 지정"],width=14,state="readonly")
        cb.grid(row=0,column=1,padx=5)
        cb.bind("<<ComboboxSelected>>",self._custom_size)
        ttk.Label(cfg,text="대진표").grid(row=0,column=2,padx=(18,2))
        ttk.Combobox(cfg,textvariable=self.layout_var,values=["중앙 결승형","좌측 시작형"],state="readonly",width=14).grid(row=0,column=3)
        for i,s in enumerate(SLOTS):
            ttk.Checkbutton(cfg,text=s,variable=self.enabled[s]).grid(row=1,column=i,sticky="w",pady=5)
        ttk.Checkbutton(cfg,text="동일 장비 중복 사용 허용",variable=self.duplicate).grid(row=1,column=4,padx=10)
        bar=ttk.Frame(f); bar.pack(fill="x",padx=8)
        ttk.Button(bar,text="팀 생성",command=self.create_teams).pack(side="left",padx=2)
        ttk.Button(bar,text="모든 팀 랜덤",command=lambda:self.randomize("all")).pack(side="left",padx=2)
        ttk.Button(bar,text="선택한 팀 랜덤",command=lambda:self.randomize("selected")).pack(side="left",padx=2)
        ttk.Button(bar,text="미선택 슬롯 랜덤",command=lambda:self.randomize("empty")).pack(side="left",padx=2)
        ttk.Button(bar,text="대진표 저장",command=self.save_tournament).pack(side="right",padx=2)
        ttk.Button(bar,text="대진표 불러오기",command=self.load_tournament).pack(side="right",padx=2)
        body=ttk.Panedwindow(f,orient="horizontal"); body.pack(fill="both",expand=True,padx=8,pady=8)
        left=ttk.Frame(body); right=ttk.Frame(body); body.add(left,weight=3); body.add(right,weight=2)
        ttk.Label(left,text="팀 목록 (팀을 선택한 뒤 항목을 지정하세요)",font=("",10,"bold")).pack(anchor="w")
        self.team_tree=ttk.Treeview(left,columns=("war","pri","sec","mel"),show="tree headings",height=18)
        self.team_tree.heading("#0",text="팀"); self.team_tree.column("#0",width=65)
        for c,h in zip(("war","pri","sec","mel"),SLOTS): self.team_tree.heading(c,text=h); self.team_tree.column(c,width=125)
        self.team_tree.pack(fill="both",expand=True)
        self.team_tree.bind("<<TreeviewSelect>>",self._team_selected)
        ttk.Label(right,text="선택 슬롯에 항목 배정",font=("",10,"bold")).pack(anchor="w")
        self.slot_var=tk.StringVar(value=SLOTS[0])
        ttk.Combobox(right,textvariable=self.slot_var,values=SLOTS,state="readonly").pack(fill="x",pady=4)
        self.family_var=tk.StringVar(); self.item_var=tk.StringVar()
        ttk.Label(right,text="계열 선택").pack(anchor="w")
        self.family_cb=ttk.Combobox(right,textvariable=self.family_var,state="readonly"); self.family_cb.pack(fill="x")
        self.family_cb.bind("<<ComboboxSelected>>",self._families_changed)
        ttk.Label(right,text="실제 항목 선택").pack(anchor="w",pady=(8,0))
        self.item_cb=ttk.Combobox(right,textvariable=self.item_var,state="readonly"); self.item_cb.pack(fill="x")
        ttk.Button(right,text="선택 항목 적용",command=self.assign_item).pack(fill="x",pady=8)
        ttk.Label(right,text="빈퀴부스는 주무기와 근접무기 슬롯을 동시에 점유합니다. 두 슬롯이 모두 활성화되어야 배정할 수 있습니다.",wraplength=300).pack(anchor="w",pady=8)
        ttk.Label(right,text="대진 결과").pack(anchor="w")
        self.match_tree=ttk.Treeview(right,columns=("a","b","winner"),show="headings",height=8)
        for c,h in zip(("a","b","winner"),("대진","팀 A","팀 B / 결과")): self.match_tree.heading(c,text=h)
        self.match_tree.pack(fill="both",expand=True)
        ttk.Button(right,text="선택 대진에서 A 승리",command=lambda:self.set_winner("A")).pack(fill="x",pady=(5,1))
        ttk.Button(right,text="선택 대진에서 B 승리",command=lambda:self.set_winner("B")).pack(fill="x")

    def _custom_size(self,event=None):
        if self.size_var.get()=="사용자 지정":
            n=simpledialog.askinteger("사용자 지정","참가 팀 수를 입력하세요 (2~128)",minvalue=2,maxvalue=128,parent=self)
            if n: self.size_var.set(str(n))
            else: self.size_var.set("8")

    def create_teams(self):
        try: n=int(self.size_var.get())
        except: n=8
        self.teams=[{s:None for s in SLOTS} for _ in range(n)]
        self._refresh_teams(); self._refresh_matches()

    def _refresh_teams(self):
        for x in self.team_tree.get_children(): self.team_tree.delete(x)
        for i,t in enumerate(self.teams):
            vals=[t[s]["name"] if t.get(s) else "" for s in SLOTS]
            self.team_tree.insert("", "end", iid=str(i), text=f"팀 {i+1}", values=vals)

    def _team_selected(self,event=None):
        self._refresh_families()

    def _refresh_families(self,event=None):
        slot=self.slot_var.get()
        cat=slot
        rows=self.store.items(cat)
        fams=sorted(set((r["family"] or r["name"]) for r in rows))
        self.family_cb["values"]=fams
        self.family_var.set(fams[0] if fams else "")
        self._families_changed()

    def _families_changed(self,event=None):
        rows=self.store.items(self.slot_var.get(),self.family_var.get())
        names=[r["name"] for r in rows]
        self.item_cb["values"]=names
        self.item_var.set(names[0] if names else "")

    def assign_item(self):
        sel=self.team_tree.selection()
        if not sel: messagebox.showwarning("팀 선택","먼저 팀을 선택하세요."); return
        slot=self.slot_var.get(); name=self.item_var.get()
        if not name: return
        row=self.store.db.execute("SELECT * FROM items WHERE name=? AND category=? AND active=1",(name,slot)).fetchone()
        if not row: return
        if row["name"].lower()=="빈퀴부스" or row["family"].lower()=="빈퀴부스":
            if not (self.enabled["주무기"].get() and self.enabled["근접무기"].get()):
                messagebox.showwarning("슬롯 조건","빈퀴부스는 주무기와 근접무기가 모두 활성화되어야 합니다."); return
            if slot not in ("주무기","근접무기"):
                messagebox.showwarning("슬롯 오류","빈퀴부스는 주무기 또는 근접무기 선택에서 배정할 수 있습니다."); return
            t=self.teams[int(sel[0])]
            t["주무기"]=dict(row); t["근접무기"]=dict(row)
        else:
            self.teams[int(sel[0])][slot]=dict(row)
        self._refresh_teams()

    def randomize(self,mode):
        if not self.teams: self.create_teams()
        selected=set(self.team_tree.selection())
        if mode=="selected" and not selected:
            messagebox.showinfo("팀 선택","랜덤 구성할 팀을 먼저 선택하세요."); return
        used=set()
        if not self.duplicate.get():
            for i,t in enumerate(self.teams):
                if mode=="all" or (mode=="selected" and str(i) in selected): continue
                for v in t.values():
                    if v: used.add(v["id"])
        for i,t in enumerate(self.teams):
            if mode=="selected" and str(i) not in selected: continue
            for s in SLOTS:
                if not self.enabled[s].get(): t[s]=None; continue
                if mode=="empty" and t[s]: continue
                if mode=="all": t[s]=None
                # paired-slot item is handled as a special candidate
                candidates=[dict(r) for r in self.store.items(s)]
                if not self.duplicate.get(): candidates=[r for r in candidates if r["id"] not in used]
                if not candidates: continue
                pick=random.choice(candidates)
                if pick["name"].lower()=="빈퀴부스" or pick["family"].lower()=="빈퀴부스":
                    if not (self.enabled["주무기"].get() and self.enabled["근접무기"].get()): continue
                    if t.get("주무기") or t.get("근접무기"): continue
                    t["주무기"]=pick; t["근접무기"]=pick
                else:
                    t[s]=pick
                if not self.duplicate.get(): used.add(pick["id"])
        self._refresh_teams()
        messagebox.showinfo("랜덤 구성","랜덤 구성을 완료했습니다. 데이터가 부족한 슬롯은 비워 두었습니다.")

    def _refresh_matches(self):
        for x in self.match_tree.get_children(): self.match_tree.delete(x)
        if not self.teams: return
        # First-round pairings; later rounds are represented by winner records in the saved state.
        for i in range(0,len(self.teams)-1,2):
            a=self._team_name(i); b=self._team_name(i+1)
            self.match_tree.insert("", "end", iid=str(i//2), values=(f"1회전 {i//2+1}",a,b))

    def _team_name(self,i):
        t=self.teams[i]
        parts=[t[s]["name"] for s in SLOTS if t.get(s)]
        return f"팀 {i+1}: "+(" / ".join(parts) if parts else "미구성")

    def set_winner(self,side):
        sel=self.match_tree.selection()
        if not sel: messagebox.showwarning("대진 선택","결과를 기록할 대진을 선택하세요."); return
        idx=int(sel[0])*2+(0 if side=="A" else 1)
        self.match_tree.set(sel[0],"winner",self._team_name(idx)+" 승리")
        self.status.set(f"{self.match_tree.set(sel[0],'winner')} 기록됨")

    def save_tournament(self):
        if not self.teams: messagebox.showwarning("저장","먼저 팀을 생성하세요."); return
        name=simpledialog.askstring("저장","토너먼트 이름",initialvalue="내 토너먼트",parent=self)
        if not name:return
        payload=json.dumps(self.teams,ensure_ascii=False)
        results={x:self.match_tree.item(x,"values") for x in self.match_tree.get_children()}
        self.store.db.execute("INSERT INTO tournaments(name,size,layout,duplicate_allowed,enabled_slots,teams_json,results_json) VALUES(?,?,?,?,?,?,?)",
          (name,len(self.teams),self.layout_var.get(),int(self.duplicate.get()),json.dumps([s for s in SLOTS if self.enabled[s].get()]),payload,json.dumps(results,ensure_ascii=False)))
        self.store.db.commit(); messagebox.showinfo("저장","토너먼트를 저장했습니다.")

    def load_tournament(self):
        rows=self.store.db.execute("SELECT id,name FROM tournaments ORDER BY id DESC").fetchall()
        if not rows: messagebox.showinfo("불러오기","저장된 토너먼트가 없습니다."); return
        names=[f'{r["id"]}: {r["name"]}' for r in rows]
        choice=simpledialog.askstring("불러오기","불러올 번호를 입력하세요:\n"+"\n".join(names),parent=self)
        if not choice:return
        try: tid=int(choice.split(":")[0])
        except:return
        row=self.store.db.execute("SELECT * FROM tournaments WHERE id=?",(tid,)).fetchone()
        if not row:return
        self.teams=json.loads(row["teams_json"]); self.layout_var.set(row["layout"]); self.duplicate.set(bool(row["duplicate_allowed"]))
        enabled=json.loads(row["enabled_slots"])
        for s in SLOTS:self.enabled[s].set(s in enabled)
        self._refresh_teams(); self._refresh_matches()
        messagebox.showinfo("불러오기","저장한 팀 구성을 불러왔습니다.")

    def _build_tiers(self):
        f=self.tab_tier
        top=ttk.Frame(f,padding=8); top.pack(fill="x")
        ttk.Label(top,text="티어표 이름").pack(side="left")
        self.tier_name=tk.StringVar(value="내 티어표")
        ttk.Entry(top,textvariable=self.tier_name,width=24).pack(side="left",padx=5)
        ttk.Button(top,text="티어 추가",command=self.add_tier).pack(side="left",padx=3)
        ttk.Button(top,text="티어표 저장",command=self.save_tier).pack(side="right",padx=3)
        ttk.Button(top,text="티어표 불러오기",command=self.load_tier).pack(side="right",padx=3)
        self.tier_area=ttk.Frame(f); self.tier_area.pack(fill="both",expand=True,padx=8,pady=5)
        bottom=ttk.LabelFrame(f,text="데이터베이스에서 이미지 목록 불러오기 (카테고리 구분은 불러올 때만 사용)",padding=8)
        bottom.pack(fill="x",padx=8,pady=8)
        self.tier_cat=tk.StringVar(value=SLOTS[0])
        ttk.Combobox(bottom,textvariable=self.tier_cat,values=SLOTS,state="readonly",width=14).pack(side="left")
        ttk.Button(bottom,text="개별 항목 선택",command=self.import_tier_items).pack(side="left",padx=4)
        ttk.Button(bottom,text="카테고리 전체 불러오기",command=lambda:self.import_tier_items(all_items=True)).pack(side="left",padx=4)
        self.pool=tk.Listbox(bottom,height=5,selectmode="extended")
        self.pool.pack(fill="x",pady=6)
        self._render_tiers()
        self.pool.bind("<ButtonPress-1>",self._pool_drag_start)
        self.pool.bind("<B1-Motion>",self._pool_drag_motion)
        self.pool.bind("<ButtonRelease-1>",self._pool_drag_end)
        self.drag_data=None

    def _render_tiers(self):
        for w in self.tier_area.winfo_children(): w.destroy()
        for i,t in enumerate(self.tier_defs):
            row=ttk.Frame(self.tier_area); row.pack(fill="x",pady=3)
            lab=tk.Label(row,text=t["name"],bg=t["color"],fg="white",font=("",14,"bold"),width=5)
            lab.pack(side="left",fill="y")
            lb=tk.Listbox(row,height=2,selectmode="extended",exportselection=False)
            lb.pack(side="left",fill="x",expand=True,padx=4)
            for item in self.tier_items:
                if item.get("tier")==i: lb.insert("end",item["name"])
            lb.bind("<ButtonPress-1>",lambda e,idx=i,box=lb:self._tier_drag_start(e,idx,box))
            lb.bind("<B1-Motion>",self._tier_drag_motion)
            lb.bind("<ButtonRelease-1>",lambda e,idx=i,box=lb:self._tier_drag_end(e,idx,box))
            ttk.Button(row,text="이름/색상",command=lambda idx=i:self.edit_tier(idx)).pack(side="right")
        self.tier_area.update_idletasks()

    def add_tier(self):
        name=simpledialog.askstring("티어 추가","티어 이름",parent=self)
        if not name:return
        c=colorchooser.askcolor(title="티어 색상 선택",parent=self)[1] or "#777777"
        self.tier_defs.append({"name":name,"color":c}); self._render_tiers()

    def edit_tier(self,i):
        n=simpledialog.askstring("티어 이름", "티어 이름",initialvalue=self.tier_defs[i]["name"],parent=self)
        if n:self.tier_defs[i]["name"]=n
        c=colorchooser.askcolor(initialcolor=self.tier_defs[i]["color"],parent=self)[1]
        if c:self.tier_defs[i]["color"]=c
        self._render_tiers()

    def import_tier_items(self,all_items=False):
        rows=self.store.items(self.tier_cat.get())
        if not rows: messagebox.showinfo("목록","해당 카테고리에 등록된 항목이 없습니다."); return
        if all_items:
            chosen=rows
        else:
            win=tk.Toplevel(self); win.title("항목 선택"); win.geometry("420x480")
            lb=tk.Listbox(win,selectmode="extended"); lb.pack(fill="both",expand=True,padx=8,pady=8)
            for r in rows:lb.insert("end",f'{r["id"]} | {r["name"]} ({r["family"]})')
            def done():
                ids={int(lb.get(i).split("|")[0].strip()) for i in lb.curselection()}
                for r in rows:
                    if r["id"] in ids:self._add_tier_item(r)
                win.destroy(); self._render_tiers()
            ttk.Button(win,text="선택 항목 추가",command=done).pack(pady=8); return
        for r in chosen:self._add_tier_item(r)
        self._render_tiers()

    def _add_tier_item(self,r):
        if not any(x["id"]==r["id"] for x in self.tier_items):
            self.tier_items.append({"id":r["id"],"name":r["name"],"image":r["image"],"tier":None})

    def _pool_drag_start(self,e):
        i=self.pool.nearest(e.y)
        if i>=0 and i<len(self.tier_items): self.drag_data=("pool",i)
    def _pool_drag_motion(self,e): pass
    def _pool_drag_end(self,e):
        if not self.drag_data:return
        x,y=self.winfo_pointerxy(); target=self.winfo_containing(x,y)
        if isinstance(target,tk.Listbox) and target is not self.pool:
            # Find target tier by listbox position in tier_area
            idx=0
            boxes=[]
            for child in self.tier_area.winfo_children():
                for w in child.winfo_children():
                    if isinstance(w,tk.Listbox): boxes.append(w)
            if target in boxes:
                self.tier_items[self.drag_data[1]]["tier"]=boxes.index(target)
                self._render_tiers()
        self.drag_data=None
    def _tier_drag_start(self,e,idx,box):
        i=box.nearest(e.y)
        names=[x for x in self.tier_items if x.get("tier")==idx]
        if 0<=i<len(names):
            item=names[i]; self.drag_data=("tier",self.tier_items.index(item))
    def _tier_drag_motion(self,e): pass
    def _tier_drag_end(self,e,idx,box):
        if self.drag_data and self.drag_data[0]=="tier":
            x,y=self.winfo_pointerxy(); target=self.winfo_containing(x,y)
            if target is self.pool:
                self.tier_items[self.drag_data[1]]["tier"]=None
            elif isinstance(target,tk.Listbox):
                boxes=[]
                for child in self.tier_area.winfo_children():
                    for w in child.winfo_children():
                        if isinstance(w,tk.Listbox):boxes.append(w)
                if target in boxes:self.tier_items[self.drag_data[1]]["tier"]=boxes.index(target)
            self._render_tiers()
        self.drag_data=None

    def save_tier(self):
        name=self.tier_name.get().strip() or "내 티어표"
        self.store.db.execute("INSERT INTO tiers(name,tiers_json,items_json) VALUES(?,?,?)",
          (name,json.dumps(self.tier_defs,ensure_ascii=False),json.dumps(self.tier_items,ensure_ascii=False)))
        self.store.db.commit(); messagebox.showinfo("저장","티어표를 저장했습니다.")
    def load_tier(self):
        rows=self.store.db.execute("SELECT id,name FROM tiers ORDER BY id DESC").fetchall()
        if not rows:messagebox.showinfo("불러오기","저장된 티어표가 없습니다.");return
        names=[f'{r["id"]}: {r["name"]}' for r in rows]
        val=simpledialog.askstring("티어표 불러오기","번호를 입력하세요:\n"+"\n".join(names),parent=self)
        if not val:return
        try:tid=int(val.split(":")[0])
        except:return
        r=self.store.db.execute("SELECT * FROM tiers WHERE id=?",(tid,)).fetchone()
        if r:
            self.tier_name.set(r["name"]);self.tier_defs=json.loads(r["tiers_json"]);self.tier_items=json.loads(r["items_json"]);self._render_tiers()

    def _build_db(self):
        f=self.tab_db
        bar=ttk.Frame(f,padding=8);bar.pack(fill="x")
        self.db_cat=tk.StringVar(value=SLOTS[0])
        ttk.Combobox(bar,textvariable=self.db_cat,values=SLOTS,state="readonly",width=14).pack(side="left")
        ttk.Button(bar,text="새 항목 추가",command=lambda:self.edit_item(None)).pack(side="left",padx=4)
        ttk.Button(bar,text="새로고침",command=self.refresh_db).pack(side="left")
        self.db_tree=ttk.Treeview(f,columns=("category","family","variant","image"),show="headings")
        for c,h in zip(("category","family","variant","image"),("분류","계열","변형","이미지 경로")):self.db_tree.heading(c,text=h)
        self.db_tree.pack(fill="both",expand=True,padx=8,pady=8)
        b=ttk.Frame(f);b.pack(fill="x",padx=8,pady=5)
        ttk.Button(b,text="선택 항목 수정",command=self.edit_selected).pack(side="left",padx=3)
        ttk.Button(b,text="선택 항목 삭제",command=self.delete_selected).pack(side="left",padx=3)
        self.refresh_db()

    def refresh_db(self):
        for x in self.db_tree.get_children():self.db_tree.delete(x)
        for r in self.store.items(self.db_cat.get()):
            self.db_tree.insert("","end",iid=str(r["id"]),values=(r["category"],r["family"],r["variant"],r["image"]),text=r["name"])
        self.db_tree["show"]="tree headings"
        self.db_tree.heading("#0",text="이름")

    def edit_selected(self):
        sel=self.db_tree.selection()
        if not sel:return
        r=self.store.db.execute("SELECT * FROM items WHERE id=?",(int(sel[0]),)).fetchone()
        self.edit_item(r)
    def edit_item(self,r):
        win=tk.Toplevel(self);win.title("항목 추가/수정");win.geometry("460x360")
        vals={"name":r["name"] if r else "","category":r["category"] if r else self.db_cat.get(),
              "family":r["family"] if r else "","variant":r["variant"] if r else "",
              "image":r["image"] if r else "","slot_cost":str(r["slot_cost"] if r else 1)}
        widgets={}
        for i,(key,label) in enumerate([("name","이름"),("category","카테고리"),("family","계열"),("variant","변형"),("image","이미지"),("slot_cost","점유 슬롯 수")]):
            ttk.Label(win,text=label).grid(row=i,column=0,padx=8,pady=7,sticky="w")
            if key=="category":
                w=ttk.Combobox(win,values=SLOTS,state="readonly")
            else:w=ttk.Entry(win)
            w.grid(row=i,column=1,padx=8,pady=7,sticky="ew")
            w.insert(0,vals[key]);widgets[key]=w
        def browse():
            p=filedialog.askopenfilename(filetypes=[("이미지","*.png *.gif *.ppm *.pgm *.jpg *.jpeg *.webp"),("모든 파일","*.*")])
            if p:widgets["image"].delete(0,"end");widgets["image"].insert(0,p)
        ttk.Button(win,text="이미지 선택",command=browse).grid(row=4,column=2,padx=4)
        def save():
            data={k:w.get().strip() for k,w in widgets.items()}
            if not data["name"]:messagebox.showwarning("필수 항목","이름을 입력하세요.");return
            try:cost=int(data["slot_cost"])
            except:cost=1
            self.store.save_item(r["id"] if r else None,data["name"],data["category"],data["family"],data["variant"],data["image"],cost)
            win.destroy();self.refresh_db();self._refresh_families()
        ttk.Button(win,text="저장",command=save).grid(row=6,column=1,pady=12)
        win.columnconfigure(1,weight=1)
    def delete_selected(self):
        sel=self.db_tree.selection()
        if not sel:return
        if messagebox.askyesno("삭제 확인","선택한 항목을 데이터베이스에서 삭제하시겠습니까?"):
            self.store.db.execute("UPDATE items SET active=0 WHERE id=?",(int(sel[0]),));self.store.db.commit();self.refresh_db()

    def _close(self):
        self.store.close();self.destroy()

if __name__=="__main__":
    App().mainloop()
