from tkinter import *
import random
import os
from tkinter import messagebox
from tkinter import ttk
from PIL import Image, ImageTk
import cv2 
import torch
from collections import Counter
from tkinter import filedialog
import serial
import time

# Detectron2 ortam kurulum
try:
    from detectron2.engine import DefaultPredictor
    from detectron2.config import get_cfg
    from detectron2.model_zoo import model_zoo
    from detectron2.utils.visualizer import Visualizer, ColorMode
    from detectron2.data import MetadataCatalog
except ImportError:
    # Ortam uygun şkilde kurulu değilse hata yönetimi
    print("UYARI: Detectron2 kütüphaneleri bulunamadı. Nesne tespiti çalışmayacak.")

class Kasa_Sistem:
    def __init__(self, penc):
        # Arayüz penceresi başlangıç
        self.penc = penc
        self.penc.geometry("1080x720+0+0")
        self.penc.title("Dana Market - Akıllı Kasa ve Ödeme Sistemi")
        self.arka_renk = "light blue"

        # 2. Arduino seri port bağlantısı
        # Haberleşme kanalını uygun şekilde seçin
        self.arduino_port = 'COM3' 
        self.ser = None
        self.baglanti_kur()

        # detectron2 model path ayarları 
        
        self.model_path = r"C:/Users/CASPER/Desktop/bitirme_modeller/a2312_1300foto9055_agirlik_performans_kayit_8kiter_Resnext101/model_final.pth"
        self.config_file_path = r"C:/Users/CASPER/Desktop/bitirme_modeller/a2312_1300foto9055_agirlik_performans_kayit_8kiter_Resnext101/config.yaml"
        
        # Model sinif isimleri(eğitim modeline uygun şekilde)
        self.model_class_names = [
            'sise_su', 'cips', 'jelibon', 'ketcap', 'mercimek', 'meyve_suyu', 
            'misir_konserve', 'sise_su', 'sivi_sabun', 'spagetti', 'sut'
        ]
        # Model İsimleri ile Arayüz İsimleri Eşleşmesi
        self.model_to_gui_map = {
            'cips': 'Cips', 'jelibon': 'Jelibon', 'ketcap': 'Ketçap', 
            'mercimek': 'Mercimek', 'meyve_suyu': 'Meyve Suyu', 
            'misir_konserve': 'Misir Konserve', 'sise_su': 'Şişe Su', 
            'sivi_sabun': 'Sivi Sabun', 'spagetti': 'Spagetti', 'sut': 'Süt'
        }

        self.predictor = None
        self.metadata = None
        self.cap = None
        self.current_frame = None

        # Arayuzdeki degiskenler
        self.musteri_ad = StringVar() 
        self.musteri_tel = StringVar() 
        self.fatura_no = StringVar()
        self.fatura_no.set(str(random.randint(10000, 99999)))
        
        self.urunler_toplami = StringVar()
        self.toplam_vergi = StringVar()
        self.genel_toplam = StringVar()
        #urunlerin tanımlamalar
        self.cips = IntVar(); 
        self.jelibon = IntVar(); 
        self.ketcap = IntVar()
        self.mercimek= IntVar(); 
        self.meyve_suyu= IntVar(); 
        self.misir_konserve = IntVar()
        self.sise_su = IntVar(); 
        self.sivi_sabun= IntVar(); 
        self.spagetti = IntVar(); 
        self.sut = IntVar()
        self.sogan = IntVar(); 
        self.domates= IntVar(); 
        self.biber = IntVar(); 
        self.limon = IntVar()
        self.patlican = IntVar(); 
        self.mandalina = IntVar(); 
        self.portakal = IntVar()
        self.elma= IntVar(); 
        self.armut = IntVar()

        self.prices = {
            "Cips": 25.50, "Jelibon": 15.00, "Ketçap": 30.75, "Mercimek": 45.20,
            "Meyve Suyu": 18.00, "Misir Konserve": 22.50, "Şişe Su": 5.00,
            "Sivi Sabun": 40.00, "Spagetti": 28.50, "Süt": 32.00, "Soğan": 12.90,
            "Domates": 24.90, "Biber": 35.00, "Limon": 19.50, "Patlican": 29.90,
            "Mandalina": 21.00, "Portakal": 23.00, "Elma": 18.50, "Armut": 26.50
        }
        self.VERGI_ORANI = 0.08 

        # Arayuz tasarimi
        
        # Ust kisimdaki baslik
        title = Label(self.penc, text="Faster R-CNN Temelli Market Kasa Sistem Arayüzü", font=("times new roman", 18, 'bold'),
                      bg="lightblue", fg="black", relief=GROOVE, bd=4)
        title.pack(fill=X)

        # F1: Musteri Bilgileri
        F1 = LabelFrame(self.penc, text="Müşteri Bilgi", font=('times new roman', 12, 'bold'), bg=self.arka_renk)
        F1.place(x=0, y=50, relwidth=1)
        
        Label(F1, text="Müşteri Adı:", bg=self.arka_renk, font=('arial', 12, 'bold')).grid(row=0, column=0, padx=15, pady=5)
        Entry(F1, textvariable=self.musteri_ad, font='arial 12', bd=3).grid(row=0, column=1, padx=5)

        Label(F1, text="Telefon No:", bg=self.arka_renk, font=('arial', 12, 'bold')).grid(row=0, column=2, padx=15, pady=5)
        Entry(F1, textvariable=self.musteri_tel, font='arial 12', bd=3).grid(row=0, column=3, padx=5)

        # F2: urun listesi
        F2 = LabelFrame(self.penc, text="Ürün Listesi", font=('times new roman', 12, 'bold'), bg=self.arka_renk)
        F2.place(x=5, y=110, width=325, height=360)

        self.canvas = Canvas(F2, bg=self.arka_renk)
        scroll_y = ttk.Scrollbar(F2, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = Frame(self.canvas, bg=self.arka_renk)
        # ekran kaydirma menusunun ayarlamaları
        self.canvas.configure(yscrollcommand=scroll_y.set)
        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.scrollable_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        
        self.canvas.pack(side="left", fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")

        # Kaydirma liste kismina urun ekleme
        self.product_data = [
            ("Cips", self.cips, "adet"), ("Jelibon", self.jelibon, "adet"),
            ("Ketçap", self.ketcap, "adet"), ("Mercimek", self.mercimek, "adet"),
            ("Meyve Suyu", self.meyve_suyu, "adet"), ("Misir Konserve", self.misir_konserve, "adet"),
            ("Şişe Su", self.sise_su, "adet"), ("Sivi Sabun", self.sivi_sabun, "adet"),
            ("Spagetti", self.spagetti, "adet"), ("Süt", self.sut, "adet"),
            ("Soğan", self.sogan, "kg"), ("Domates", self.domates, "kg"),
            ("Biber", self.biber, "kg"), ("Limon", self.limon, "kg"),
            ("Patlican", self.patlican, "kg"), ("Mandalina", self.mandalina, "kg"),
            ("Portakal", self.portakal, "kg"), ("Elma", self.elma, "kg"),
            ("Armut", self.armut, "kg")
        ]
        self.spinbox_widgets = {}

        for (p_name, p_var, u_type) in self.product_data:
            fr = Frame(self.scrollable_frame, bg=self.arka_renk)
            fr.pack(fill="x", pady=2)
            # hatali eklemeleri engellemek icin ayrica checkbutton(nam-i deger "tik") eklendi
            Checkbutton(fr, variable=p_var, bg=self.arka_renk, activebackground=self.arka_renk).pack(side="left")
            Label(fr, text=p_name, font=('times new roman', 11), width=13, anchor="w", bg=self.arka_renk).pack(side="left")
            
            if u_type == "kg":
                spin = Spinbox(fr, from_=0.0, to=10.0, increment=0.5, format="%.2f", width=5)
            else:
                spin = Spinbox(fr, from_=0, to=10, width=5)
            spin.pack(side="right", padx=5)
            self.spinbox_widgets[p_name] = spin

        # F_Ozet: Fatura Özeti
        F_Ozet = LabelFrame(self.penc, text="Özet", bg=self.arka_renk)
        F_Ozet.place(x=5, y=475, width=325, height=100)
        
        Label(F_Ozet, text="Ürün Toplamı:", bg=self.arka_renk).grid(row=0, column=0, sticky="w", padx=5)
        Entry(F_Ozet, textvariable=self.urunler_toplami, width=15, state='readonly').grid(row=0, column=1)
        
        Label(F_Ozet, text="Vergi (%8):", bg=self.arka_renk).grid(row=1, column=0, sticky="w", padx=5)
        Entry(F_Ozet, textvariable=self.toplam_vergi, width=15, state='readonly').grid(row=1, column=1)

        Label(F_Ozet, text="Genel Toplam:", bg=self.arka_renk, font=('bold')).grid(row=2, column=0, sticky="w", padx=5)
        Entry(F_Ozet, textvariable=self.genel_toplam, width=15, state='readonly', font=('bold')).grid(row=2, column=1)

        # F3: buton ayarlama kismi
        F3 = Frame(self.penc, bg=self.arka_renk)
        F3.place(x=5, y=580, width=325, height=130)

        # 1. HESAPLA
        Button(F3, text="HESAPLA", bg="#4CAF50", fg="white", font=('arial', 10, 'bold'),
               command=self.hesapla_toplam).place(x=0, y=0, width=155, height=40)

        # 2. TEMİZLE
        Button(F3, text="TEMİZLE", bg="#f44336", fg="white", font=('arial', 10, 'bold'),
               command=self.clear_data).place(x=165, y=0, width=155, height=40)

        # 3. KART TANIMLA (Yeni Eklenen)
        Button(F3, text="KART TANIMLA\n(Kayıt Ol)", bg="#FF9800", fg="white", font=('arial', 10, 'bold'),
               command=self.kart_kayit_baslat).place(x=0, y=50, width=155, height=50)

        # 4. ÖDEME AL
        Button(F3, text="ÖDEME AL\n(RFID)", bg="#2196F3", fg="white", font=('arial', 10, 'bold'),
               command=self.rfid_odeme_baslat).place(x=165, y=50, width=155, height=50)


        # F_Kamera: Kamera Alanı    
        self.kamera_w, self.kamera_h = 390, 219  # normalde farkli cozunurlukte bulunan kamera goruntusunun gui de belli bir kisma sigdirma
        F_Cam = LabelFrame(self.penc, text="Kamera & Tespit", font=('bold'), bg=self.arka_renk)
        F_Cam.place(x=340, y=110, width=400, height=550)
        
        self.kamera_lbl = Label(F_Cam, bg="black", text="Kamera Kapalı")
        self.kamera_lbl.place(x=5, y=5, width=self.kamera_w, height=self.kamera_h)
        
        Button(F_Cam, text="Kameradan Tara", bg="orange", command=self.capture_and_detect).place(x=5, y=230, width=190)
        Button(F_Cam, text="Dosya Yükle", bg="cyan", command=self.upload_and_detect).place(x=200, y=230, width=190)
        
        self.seg_lbl = Label(F_Cam, bg="gray", text="Sonuç")
        self.seg_lbl.place(x=5, y=270, width=self.kamera_w, height=self.kamera_h)

        # F4: Fis Alani
        F4 = LabelFrame(self.penc, text="Fiş / Fatura", font=('bold'), bg="white")
        F4.place(x=750, y=110, width=320, height=550)
        
        self.txt_fatura = Text(F4, font=('consolas', 10))
        self.txt_fatura.pack(fill=BOTH, expand=1)

        # Baslangic fonksiyonlari
        self.welcome_bill()
        self.load_d2_model()
        self.start_camera_feed()
        self.check_serial_loop() # Arduino dinlemeyi başlat

    # Arduino portundan seri iletisim icin faturayı bekliyor
    def baglanti_kur(self):
        """Arduino ile seri bağlantıyı başlatır."""
        try:
            self.ser = serial.Serial(self.arduino_port, 9600, timeout=0.1)  # baudraud ve timeout belirledik, arduino ile ayni olmak zorunda 
            time.sleep(2) # Reset için bekle
            print(f"Arduino {self.arduino_port} üzerinden bağlandı.")
        except Exception as e:
            print(f"UYARI: Arduino bağlanamadı! ({e})")
            self.ser = None

    def check_serial_loop(self):   # Haberlesmenin denetlenmesi icin belli araliklarda kontrol
        #Sürekli arka planda Arduino'dan gelen mesajları dinler.
        if self.ser and self.ser.is_open and self.ser.in_waiting > 0:
            try:
                line = self.ser.readline().decode('utf-8', errors='ignore').strip()  # .strip bosluklari silen metod
                if line:
                    self.arduino_mesajini_isle(line)
            except Exception as e:
                print(f"Okuma hatası: {e}")
        
        # 100 ms periyotla calisti bu kismi. Surekli calissaydi on bellek mesgul olurdu
        self.penc.after(100, self.check_serial_loop)

    def arduino_mesajini_isle(self, msg):
        #Gelen mesajlara gore islem yapar.
        print(f"Arduino Mesajı: {msg}")
        
        # Arduino odeme kismi 
        if msg.startswith("SONUC:ONAY"):
            # Musteri kayit kontrol 
            tel = msg.split(":")[2]
            messagebox.showinfo("Ödeme Başarılı", f"Müşteri ({tel}) ödemesi onaylandı.\nTeşekkürler!")
            
        # Eger ilgili musteri telefonuna ait degilse hata mesaji
        elif msg.startswith("SONUC:RED"):
            sebep = msg.split(":")[2]
            if sebep == "Eslesmedi":
                detay = "Bu kart bu telefon numarasına ait değil!"
            elif sebep == "SistemdeYok":
                detay = "Bu telefon numarası Arduino'da kayıtlı değil."
            else:
                detay = "Kart tanımlı değil."
            messagebox.showerror("Ödeme Reddedildi", f"{detay}")

        # kayit kismi
        elif msg.startswith("KAYIT:YENI"):
            tel = msg.split(":")[2]
            messagebox.showinfo("Kayıt Başarılı", f"{tel} numarası için yeni kart tanımlandı.")
        
        # kayitlari guncelle kismi
        elif msg.startswith("KAYIT:GUNCEL"):
            tel = msg.split(":")[2]
            messagebox.showinfo("Güncelleme", f"{tel} numarasının kartı güncellendi.")
        
        elif msg.startswith("KAYIT:DOLU"):
            messagebox.showerror("Hata", "Arduino hafızası dolu! Yeni kayıt yapılamaz.")

        # seri iletisim icin kart kaydi yapma kismi
    def kart_kayit_baslat(self):
        #Arduino'yu kayit moduna sokar
        tel = self.musteri_tel.get().strip()
        
        if not tel:
            messagebox.showwarning("Eksik Bilgi", "Lütfen kayıt edilecek telefon numarasını giriniz.")
            return
        
        # Arduino Protokolü: REGISTER:555  (ornek sayi bu)
        komut = f"REGISTER:{tel}\n"
        
        if self.ser and self.ser.is_open:
            self.ser.write(komut.encode('utf-8'))
            messagebox.showinfo("Kayıt Bekleniyor", f"Lütfen Arduino LCD ekranına bakın.\n{tel} numarası için kartı okutunuz.")
        else:
            messagebox.showerror("Hata", "Arduino bağlı değil.")

    def rfid_odeme_baslat(self):
        #Arduino'yu ödeme moduna sokar.
        # once faturada ucret olmasi icin hesaplama yap
        self.hesapla_toplam()
        
        # faturayi "TL" olarak yaz 
        tutar = self.genel_toplam.get().replace(" TL", "").strip()  # veri gonderimi oncesinde "TL" ifadesini siliyor ve sadece sayi ifadesi kaliyor ekranda 
        tel = self.musteri_tel.get().strip()

        if not tel:
            messagebox.showwarning("Eksik Bilgi", "Müşteri telefonu giriniz.")
            return
        
        if not tutar or float(tutar) == 0:
            messagebox.showwarning("Sepet Boş", "Ödenecek tutar 0 TL olamaz.")
            return

        # Arduino Protokolü: CHECK:555:150.50
        komut = f"CHECK:{tel}:{tutar}\n"
        
        if self.ser and self.ser.is_open:
            self.ser.write(komut.encode('utf-8'))
            messagebox.showinfo("Kart Bekleniyor", "Lütfen Kartı Okutunuz (LCD'ye bakınız).")
        else:
            messagebox.showerror("Hata", "Arduino bağlı değil.")

    def hesapla_toplam(self):
        #Sepeti hesaplar ve fisi gunceller
        toplam = 0.0
        self.welcome_bill()
        
        # burada eklenen ifadeleri kontrol ederek ucrete ekliyor
        for (name, var, unit) in self.product_data:
            if var.get() == 1:
                try:
                    qty = float(self.spinbox_widgets[name].get())
                    if qty > 0:
                        fiyat = qty * self.prices[name]
                        toplam += fiyat
                        # Fişe yaz
                        self.txt_fatura.insert(END, f"{name[:12].ljust(12)} {str(qty).center(5)} {fiyat:.2f}\n")
                except:
                    pass
        
        vergi = toplam * self.VERGI_ORANI
        genel = toplam + vergi
        
        self.urunler_toplami.set(f"{toplam:.2f} TL")
        self.toplam_vergi.set(f"{vergi:.2f} TL")
        self.genel_toplam.set(f"{genel:.2f} TL")
        
        self.txt_fatura.insert(END, "\n--------------------------------\n")
        self.txt_fatura.insert(END, f"TOPLAM   : {genel:.2f} TL\n")
        self.txt_fatura.insert(END, "--------------------------------\n")

    def welcome_bill(self):
        #Fis basligini yazar.
        self.txt_fatura.delete('1.0', END)
        self.txt_fatura.insert(END, "\tDANA MARKET\n")
        self.txt_fatura.insert(END, f"Fatura No: {self.fatura_no.get()}\n")
        self.txt_fatura.insert(END, f"Müşteri  : {self.musteri_ad.get()}\n")
        self.txt_fatura.insert(END, f"Telefon  : {self.musteri_tel.get()}\n")
        self.txt_fatura.insert(END, "--------------------------------\n")
        self.txt_fatura.insert(END, "Ürün         Adet   Fiyat\n")
        self.txt_fatura.insert(END, "--------------------------------\n")

    def clear_data(self):
        #butun arayuzu temizler
        if messagebox.askyesno("Temizle", "Tüm alanlar temizlensin mi?"):
            self.musteri_ad.set("")
            self.musteri_tel.set("")
            self.fatura_no.set(str(random.randint(10000, 99999)))
            self.urunler_toplami.set("")
            self.toplam_vergi.set("")
            self.genel_toplam.set("")
            
            for (p, v, u) in self.product_data:
                v.set(0)
                self.spinbox_widgets[p].delete(0, END)
                self.spinbox_widgets[p].insert(0, "0" if u != "kg" else "0.0")
            
            self.welcome_bill()

        # alinan goruntuyu analiz etme kismi (colab kisminda da vardi)
    def load_d2_model(self):
        if not os.path.exists(self.model_path):
            return
        try:
            cfg = get_cfg()
            if os.path.exists(self.config_file_path):
                cfg.merge_from_file(self.config_file_path)
            else:
                cfg.merge_from_file(model_zoo.get_config_file("COCO-InstanceSegmentation/mask_rcnn_R_50_FPN_3x.yaml"))
            
            cfg.MODEL.WEIGHTS = self.model_path
            cfg.MODEL.ROI_HEADS.NUM_CLASSES = len(self.model_class_names)
            cfg.MODEL.ROI_HEADS.SCORE_THRESH_TEST = 0.5
            cfg.MODEL.DEVICE = "cpu" # GPU varsa "cuda" yapın
            
            self.predictor = DefaultPredictor(cfg)  # tahmin modeline ait ekleme yappıldı. predictro != none artık 
            
            # Metadata, egitilen modelin config.yaml ve model_final.pth yollari verildi en ust satirlarda 
            dataset_name = "my_custom_data"
            if dataset_name in MetadataCatalog.list():
                MetadataCatalog.remove(dataset_name)
            MetadataCatalog.get(dataset_name).set(thing_classes=self.model_class_names)
            self.metadata = MetadataCatalog.get(dataset_name)
            print("Model Yüklendi.")
        except Exception as e:
            print(f"Model yüklenirken hata: {e}")

    def start_camera_feed(self):   # Kameranin cozunurluk ile ilgili olceklendirme burada yapiliyor
        try:
            self.cap = cv2.VideoCapture(0)  #eldeki kameraya gore buradaki sayiyi degistirebiliriz orn: webcam icin "1" olacak
            self.cap.set(3, 1280)
            self.cap.set(4, 720)
            self.update_camera_feed()
        except:
            pass

    def update_camera_feed(self):  # kamera karesi yenileme dongusu
        if self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                self.current_frame = frame.copy()
                img = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), (self.kamera_w, self.kamera_h))
                self.imgtk_preview = ImageTk.PhotoImage(image=Image.fromarray(img))
                self.kamera_lbl.config(image=self.imgtk_preview, text="")
        self.penc.after(20, self.update_camera_feed)

    def capture_and_detect(self):  
        if self.predictor and self.current_frame is not None:
            self.detect_image(self.current_frame)
        else:
            messagebox.showwarning("Uyarı", "Model yüklenmedi veya kamera açık değil.")

    def upload_and_detect(self):
        path = filedialog.askopenfilename()
        if path:
            img = cv2.imread(path)
            if img is not None:
                self.detect_image(img)

    def detect_image(self, img_bgr):  # .pth ve .yaml kullanarak gorseller uzerinde analiz yapildiktan sonra burada gorsellestiriliyor
        try:
            # 1. TESPİT
            outputs = self.predictor(img_bgr)
            
            # 2. GÖRSELLEŞTİRME
            v = Visualizer(img_bgr[:, :, ::-1], metadata=self.metadata, scale=1.0)
            out = v.draw_instance_predictions(outputs["instances"].to("cpu"))
            res_rgb = out.get_image()
            
            # GUI'ye bas
            final_img = cv2.resize(res_rgb, (self.kamera_w, self.kamera_h))
            self.imgtk_res = ImageTk.PhotoImage(image=Image.fromarray(final_img))
            self.seg_lbl.config(image=self.imgtk_res, text="")
            
            # tespit edilen nesneler bir listeye ekleniyorr
            classes = outputs["instances"].pred_classes.to("cpu").numpy()
            counts = Counter(classes)
            
            added_items = []
            for idx, count in counts.items():
                if idx < len(self.model_class_names):
                    model_name = self.model_class_names[idx]
                    gui_name = self.model_to_gui_map.get(model_name)
                    
                    if gui_name and gui_name in self.spinbox_widgets:
                        # Checkbox'i isaretle
                        # 
                        for prod in self.product_data:
                            if prod[0] == gui_name:
                                prod[1].set(1) # Checkbox set
                                spin = self.spinbox_widgets[gui_name]
                                cur = float(spin.get())
                                spin.delete(0, END)
                                spin.insert(0, str(int(cur + count)))
                                added_items.append(f"{count}x {gui_name}")
            
            if added_items:  # checkbox isaretli olan urunler fatura ekleniyor(hatali ekleme engellemek icin)
                messagebox.showinfo("Tespit", "Eklendi:\n" + "\n".join(added_items))
            else:
                messagebox.showinfo("Sonuç", "Nesne bulunamadı veya listeyle eşleşmedi.")

        except Exception as e:
            print(f"Tespit hatası: {e}")

# hazirlanan kodu baslatma kismi 
if __name__ == "__main__":
    root = Tk()
    app = Kasa_Sistem(root)
    
    def on_closing():
        if app.cap: app.cap.release()
        if app.ser: app.ser.close()
        root.destroy()
        # pencere kapama kismi 
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()