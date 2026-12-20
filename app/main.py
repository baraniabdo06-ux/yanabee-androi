from kivy.app import App
from kivy.lang import Builder
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.spinner import Spinner
from kivy.uix.scrollview import ScrollView
from kivy.uix.filechooser import FileChooserIconView
from kivy.core.window import Window
from kivy.utils import platform
import shutil
import tempfile
import sqlite3
from datetime import datetime
import os
from db import products, dashboard, daily_profit, add_product, add_sale_items, add_purchase_items, add_expense, recent_sales, return_sale, cancel_sale, backup_database, restore_database

if platform != 'android':
    Window.size=(420,800)
BG=(0.055,0.10,0.15,1); PANEL=(0.09,0.16,0.22,1); ACCENT=(0.10,0.62,0.56,1); WHITE=(0.94,0.97,0.98,1)

class Yanabee(App):
    title='الينابيع النقية'
    REQUEST_BACKUP = 7311
    REQUEST_RESTORE = 7312
    def build(self):
        self.zoom_scale=1.0
        self.root=BoxLayout(orientation='vertical', spacing=8, padding=10)
        self.root.canvas.before.clear()
        with self.root.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*BG); self.bg=Rectangle(pos=self.root.pos,size=self.root.size)
        self.root.bind(pos=self._bg,size=self._bg)
        topbar=BoxLayout(orientation='horizontal',size_hint_y=None,height=54,spacing=5)
        self.header=Label(text='[b]الينابيع النقية[/b]',markup=True,color=WHITE,halign='center')
        topbar.add_widget(self.header)
        topbar.add_widget(self.btn('A−',lambda:self.set_zoom(-0.1)))
        topbar.add_widget(self.btn('A+',lambda:self.set_zoom(0.1)))
        topbar.add_widget(self.btn('ملء الشاشة',self.toggle_fullscreen))
        self.root.add_widget(topbar)
        self.scroll=ScrollView(do_scroll_x=False,bar_width=5)
        self.body=BoxLayout(orientation='vertical',spacing=8,size_hint_y=None)
        self.body.bind(minimum_height=self.body.setter('height'))
        self.scroll.add_widget(self.body)
        self.root.add_widget(self.scroll)
        nav=GridLayout(cols=3,size_hint_y=None,height=104,spacing=6)
        for title,fn in [('الرئيسية',self.home),('الأصناف',self.products_view),('بيع',self.sale_popup),('شراء',self.purchase_popup),('مصروف',self.expense_popup),('نسخ احتياطي',self.backup_popup)]:
            nav.add_widget(self.btn(title,fn))
        self.root.add_widget(nav)
        if platform == 'android':
            try:
                from android import activity
                activity.bind(on_activity_result=self.on_activity_result)
            except Exception:
                pass
        self.home()
        return self.root
    def _bg(self,*a): self.bg.pos=self.root.pos; self.bg.size=self.root.size
    def btn(self,text,fn):
        b=Button(text=text,background_normal='',background_color=ACCENT,color=WHITE,bold=True,font_size=16*self.zoom_scale if hasattr(self,'zoom_scale') else 16)
        b.bind(on_release=lambda *_:fn()); return b
    def label(self,text,size=16,height=40): return Label(text=text,color=WHITE,font_size=size*self.zoom_scale,size_hint_y=None,height=height,halign='right',valign='middle')
    def set_zoom(self,delta):
        self.zoom_scale=max(0.8,min(1.4,round(self.zoom_scale+delta,2)))
        self.home()
    def toggle_fullscreen(self):
        Window.fullscreen=not bool(Window.fullscreen)

    def clear(self): self.body.clear_widgets()
    def home(self):
        self.clear(); d=dashboard(); profit=daily_profit()
        self.body.add_widget(self.label('ملخص النشاط',22,48))
        cards=[('عدد الأصناف',f"{d['products']}"),('مبيعات اليوم بعد الخصم والمرتجعات',f"{profit['net_sales']:.2f} د.ل")]
        for k,v in cards:
            box=BoxLayout(size_hint_y=None,height=66,padding=10)
            from kivy.graphics import Color, RoundedRectangle
            with box.canvas.before: Color(*PANEL); RoundedRectangle(pos=box.pos,size=box.size,radius=[10])
            box.add_widget(self.label(k,15)); box.add_widget(self.label(v,17)); self.body.add_widget(box)
        self.body.add_widget(self.label('حساب ربح اليوم',20,46))
        profit_rows=[('إجمالي المبيعات قبل الخصم',profit['gross_sales']),('الخصومات',-profit['discounts']),('مرتجعات اليوم',-profit['returns']),('صافي المبيعات',profit['net_sales']),('تكلفة البضاعة المباعة',-profit['net_cogs']),('مجمل الربح',profit['gross_profit']),('مصروفات اليوم',-profit['expenses']),('صافي ربح اليوم',profit['net_profit'])]
        for k,v in profit_rows:
            box=BoxLayout(size_hint_y=None,height=52,padding=8)
            from kivy.graphics import Color, RoundedRectangle
            with box.canvas.before: Color(*PANEL); RoundedRectangle(pos=box.pos,size=box.size,radius=[8])
            box.add_widget(self.label(k,14)); box.add_widget(self.label(f"{v:+.2f} د.ل" if v<0 else f"{v:.2f} د.ل",15)); self.body.add_widget(box)
        stock_cards=[('المخزون بسعر الشراء',d['stock_cost']),('المخزون بسعر البيع',d['stock_sell'])]
        for k,v in stock_cards:
            box=BoxLayout(size_hint_y=None,height=58,padding=8)
            from kivy.graphics import Color, RoundedRectangle
            with box.canvas.before: Color(*PANEL); RoundedRectangle(pos=box.pos,size=box.size,radius=[8])
            box.add_widget(self.label(k,14)); box.add_widget(self.label(f"{v:.2f} د.ل",15)); self.body.add_widget(box)
        self.body.add_widget(self.label('آخر فواتير المبيعات',18,44))
        for s in recent_sales(5):
            line=BoxLayout(size_hint_y=None,height=42,spacing=5)
            line.add_widget(self.label(f"{s['invoice_no']}  |  {s['total']:.2f} د.ل  |  {s['date']}",12,40))
            if s['status']=='posted':
                line.add_widget(self.btn('إرجاع',lambda _,sid=s['id']:self.return_popup(sid)))
                line.add_widget(self.btn('إلغاء',lambda _,sid=s['id']:self.cancel_popup(sid)))
            self.body.add_widget(line)
    def products_view(self):
        self.clear(); self.body.add_widget(self.label('الأصناف والمخزون',21,46))
        scroll=ScrollView(); listing=GridLayout(cols=1,spacing=5,size_hint_y=None); listing.bind(minimum_height=listing.setter('height'))
        all_products=products()
        for p in all_products:
            listing.add_widget(self.label(f"{p['name']}  —  {p['stock']:g} {p['unit']}\nشراء {p['cost']:.2f} | بيع {p['price']:.2f} د.ل",14,58))
        total_cost=sum(float(p['stock'])*float(p['cost']) for p in all_products)
        total_sell=sum(float(p['stock'])*float(p['price']) for p in all_products)
        self.body.add_widget(self.label(f'إجمالي المخزون بسعر الشراء: {total_cost:.2f} د.ل',14,38))
        self.body.add_widget(self.label(f'إجمالي المخزون بسعر البيع: {total_sell:.2f} د.ل',14,38))
        scroll.add_widget(listing); self.body.add_widget(scroll)
        self.body.add_widget(self.btn('إضافة صنف جديد',self.product_popup))
    def field(self,hint,default=''):
        return TextInput(hint_text=hint,text=str(default),multiline=False,size_hint_y=None,height=46*self.zoom_scale,halign='right',padding=10,font_size=16*self.zoom_scale)
    def popup(self,title,content,height=470):
        p=Popup(title=title,content=content,size_hint=(.94,None),height=height,auto_dismiss=True); p.open(); return p
    def product_popup(self):
        box=BoxLayout(orientation='vertical',spacing=8,padding=10)
        name=self.field('اسم الصنف'); unit=Spinner(text='ستيكة',values=('ستيكة','حبة بالطرف','حبة'),size_hint_y=None,height=46)
        cost=self.field('سعر الشراء'); price=self.field('سعر البيع'); qty=self.field('الكمية الحالية','0')
        for w in (name,unit,cost,price,qty): box.add_widget(w)
        def save(*_):
            try:
                if not name.text.strip(): raise ValueError('اكتب اسم الصنف')
                add_product(name.text.strip(),unit.text,cost.text,price.text,qty.text or 0); pop.dismiss(); self.products_view()
            except Exception as e: self.alert(str(e))
        box.add_widget(self.btn('حفظ الصنف',save)); pop=self.popup('إضافة صنف',box,390)
    def choose_product(self):
        ps=products()
        if not ps: raise ValueError('أضف صنفاً أولاً')
        return ps
    def transaction_popup(self,kind):
        try: ps=self.choose_product()
        except Exception as e: self.alert(str(e)); return
        box=BoxLayout(orientation='vertical',spacing=8,padding=10)
        sp=Spinner(text=ps[0]['name'],values=tuple(p['name'] for p in ps),size_hint_y=None,height=46)
        qty=self.field('الكمية'); amount=self.field('سعر الوحدة')
        paid=self.field('المبلغ المدفوع','0'); note=self.field('ملاحظة')
        discount=self.field('الخصم على الفاتورة (للمبيعات فقط)','0') if kind=='sale' else None
        cart=[]
        cart_label=self.label('السلة فارغة',13,90)
        for w in (sp,qty,amount): box.add_widget(w)
        def add_line(*_):
            try:
                product=next(x for x in ps if x['name']==sp.text)
                q=float(qty.text); unit_amount=float(amount.text)
                if q<=0 or unit_amount<0: raise ValueError('راجع الكمية والسعر')
                cart.append((product['id'],q,unit_amount,product['name']))
                cart_label.text='\n'.join(f'{i+1}. {name} — {q:g} × {price:.2f} = {q*price:.2f} د.ل' for i,(_,q,price,name) in enumerate(cart))
                qty.text=''; amount.text=''
            except Exception as e: self.alert(str(e))
        box.add_widget(self.btn('إضافة الصنف إلى الفاتورة',add_line))
        box.add_widget(cart_label)
        if discount is not None: box.add_widget(discount)
        for w in (paid,note): box.add_widget(w)
        def save(*_):
            try:
                if not cart: raise ValueError('أضف صنفاً إلى الفاتورة أولاً')
                items=[(pid,q,price) for pid,q,price,_ in cart]
                if kind=='sale': inv,total=add_sale_items(items,paid.text,note.text,discount.text or 0)
                else: inv,total=add_purchase_items(items,paid.text,note.text)
                pop.dismiss(); self.alert(f'تم حفظ الفاتورة {inv}\nعدد البنود: {len(items)}\nالإجمالي بعد الخصم: {total:.2f} د.ل'); self.home()
            except Exception as e: self.alert(str(e))
        box.add_widget(self.btn('اعتماد الفاتورة وحفظها',save)); pop=self.popup('فاتورة بيع متعددة الأصناف' if kind=='sale' else 'فاتورة شراء متعددة الأصناف',box,650 if kind=='sale' else 590)
    def sale_popup(self): self.transaction_popup('sale')
    def purchase_popup(self): self.transaction_popup('purchase')
    def expense_popup(self):
        box=BoxLayout(orientation='vertical',spacing=8,padding=10); cat=self.field('نوع المصروف'); amount=self.field('القيمة بالدينار'); note=self.field('ملاحظة')
        for w in (cat,amount,note): box.add_widget(w)
        def save(*_):
            try: add_expense(cat.text or 'عام',amount.text,note.text); pop.dismiss(); self.alert('تم تسجيل المصروف'); self.home()
            except Exception as e: self.alert(str(e))
        box.add_widget(self.btn('حفظ المصروف',save)); pop=self.popup('تسجيل مصروف',box,300)
    def cancel_popup(self,sale_id):
        box=BoxLayout(orientation='vertical',spacing=8,padding=10)
        box.add_widget(self.label('سيتم إلغاء الفاتورة وعكس الكمية إلى المخزون مع الاحتفاظ بسجلها في النظام.',14,100))
        def do_cancel(*_):
            try:
                cancel_sale(sale_id); pop.dismiss(); self.alert('تم إلغاء الفاتورة وعكس المخزون'); self.home()
            except Exception as e: self.alert(str(e))
        box.add_widget(self.btn('تأكيد الإلغاء',do_cancel)); pop=self.popup('إلغاء فاتورة',box,240)
    def return_popup(self,sale_id):
        box=BoxLayout(orientation='vertical',spacing=8,padding=10)
        box.add_widget(self.label('سيتم إرجاع كامل الكمية المتبقية من الفاتورة وإضافتها للمخزون.',14,90))
        def do_return(*_):
            try:
                total=return_sale(sale_id); pop.dismiss(); self.alert(f'تم تسجيل المرتجع بقيمة {total:.2f} د.ل'); self.home()
            except Exception as e: self.alert(str(e))
        box.add_widget(self.btn('تأكيد إرجاع الفاتورة',do_return)); pop=self.popup('إرجاع بضاعة',box,220)
    def backup_popup(self):
        box=BoxLayout(orientation='vertical',spacing=8,padding=10)
        info=self.label('تصدير نسخة كاملة من قاعدة البيانات إلى الهاتف، ثم مشاركتها عبر واتساب أو أي تطبيق آخر.',14,100); box.add_widget(info)
        def save(*_):
            try:
                if platform == 'android':
                    self.export_backup_android()
                    pop.dismiss()
                else:
                    from db import app_data_dir
                    dest=os.path.join(app_data_dir(),'نسخة-احتياطية-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite')
                    backup_database(dest); pop.dismiss(); self.alert('تم إنشاء النسخة الاحتياطية في:\n'+dest)
            except Exception as e: self.alert(str(e))
        box.add_widget(self.btn('تصدير ومشاركة نسخة احتياطية',save))
        box.add_widget(self.btn('استعادة نسخة احتياطية',self.restore_popup))
        pop=self.popup('النسخ الاحتياطي',box,270)
    def export_backup_android(self):
        from jnius import autoclass
        Intent=autoclass('android.content.Intent')
        activity=autoclass('org.kivy.android.PythonActivity').mActivity
        intent=Intent(Intent.ACTION_CREATE_DOCUMENT)
        intent.addCategory(Intent.CATEGORY_OPENABLE)
        intent.setType('application/vnd.sqlite3')
        intent.putExtra(Intent.EXTRA_TITLE,'نسخة-احتياطية-الينابيع-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite')
        activity.startActivityForResult(intent,self.REQUEST_BACKUP)
    def restore_popup(self):
        if platform == 'android':
            from jnius import autoclass
            Intent=autoclass('android.content.Intent')
            activity=autoclass('org.kivy.android.PythonActivity').mActivity
            intent=Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType('*/*')
            activity.startActivityForResult(intent,self.REQUEST_RESTORE)
            return
        chooser=FileChooserIconView(filters=['*.sqlite','*.db'],path=os.path.expanduser('~'))
        outer=BoxLayout(orientation='vertical',spacing=6,padding=6); outer.add_widget(chooser)
        def restore(*_):
            try:
                if not chooser.selection: raise ValueError('اختر ملف النسخة الاحتياطية أولاً')
                restore_database(chooser.selection[0]); pop.dismiss(); self.alert('تمت استعادة النسخة الاحتياطية بنجاح'); self.home()
            except Exception as e: self.alert(str(e))
        outer.add_widget(self.btn('استعادة الملف المحدد',restore)); pop=self.popup('اختيار نسخة احتياطية',outer,600)
    def on_activity_result(self, request_code, result_code, intent):
        try:
            from jnius import autoclass
            Activity=autoclass('android.app.Activity')
            if result_code != Activity.RESULT_OK or intent is None:
                return
            uri=intent.getData()
            if uri is None: return
            activity=autoclass('org.kivy.android.PythonActivity').mActivity
            resolver=activity.getContentResolver()
            if request_code == self.REQUEST_BACKUP:
                from db import db_path
                source=db_path()
                output=resolver.openOutputStream(uri)
                try:
                    with open(source,'rb') as src:
                        while True:
                            chunk=src.read(1024*1024)
                            if not chunk: break
                            output.write(chunk)
                finally:
                    output.close()
                self.share_backup_android(uri)
            elif request_code == self.REQUEST_RESTORE:
                from db import db_path, restore_database
                fd,resolver_stream=None,None
                input_stream=resolver.openInputStream(uri)
                temp=os.path.join(os.path.dirname(db_path()),'restore-selected.sqlite')
                try:
                    with open(temp,'wb') as dst:
                        while True:
                            value=input_stream.read()
                            if value < 0: break
                            dst.write(bytes((value,)))
                finally:
                    input_stream.close()
                restore_database(temp)
                try: os.remove(temp)
                except OSError: pass
                self.alert('تم استرجاع النسخة الاحتياطية بنجاح')
                self.home()
        except Exception as e:
            self.alert('تعذرت العملية: '+str(e))
    def share_backup_android(self, uri):
        from jnius import autoclass
        Intent=autoclass('android.content.Intent')
        activity=autoclass('org.kivy.android.PythonActivity').mActivity
        share=Intent(Intent.ACTION_SEND)
        share.setType('application/vnd.sqlite3')
        share.putExtra(Intent.EXTRA_STREAM,uri)
        share.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        chooser=Intent.createChooser(share,'مشاركة النسخة الاحتياطية')
        activity.startActivity(chooser)
    def alert(self,msg):
        content=BoxLayout(orientation='vertical',padding=12); content.add_widget(self.label(msg,15,100)); content.add_widget(self.btn('حسناً',lambda:p.dismiss())); p=self.popup('تنبيه',content,210)

if __name__=='__main__': Yanabee().run()
