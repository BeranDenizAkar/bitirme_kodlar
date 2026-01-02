#include <SPI.h>
#include <MFRC522.h> // rfid kutuphanesi
#include <Wire.h>    
#include <LiquidCrystal_I2C.h>  //lcd ekran kutuphanesi
 
#define RST_PIN         9  //rc522 reset pin tanimi
#define SS_PIN          10  // rc522 select pin tanimi

MFRC522 mfrc522(SS_PIN, RST_PIN);   
LiquidCrystal_I2C lcd(0x27, 16, 2); 

// dinamik musteri kayit
struct Kullanici {
  String telefon;  //seri iletisim "string" ifadelerle yapilir
  String kartUID;
  bool aktif; // Bu kayıt dolu mu?
};  // farkli türlerdeki variables icin struct yapisi kullanildi

// Maksimum 10 kullanıcı kaydedebiliriz (Arttırılabilir)
#define MAX_KULLANICI 10
Kullanici kullanicilar[MAX_KULLANICI]; 

//  MODLAR 
enum SistemModu { BOSTA, ODEME_BEKLEME, KAYIT_BEKLEME };
SistemModu mod = BOSTA;

// Geçici Değişkenler
String islemTelefon = "";
String islemTutar = "";

void setup() {
  Serial.begin(9600);  // seri iletisim baslangic
  SPI.begin();      
  mfrc522.PCD_Init(); 
  
  lcd.begin(); 
  lcd.backlight();
  
  lcd.setCursor(0,0); lcd.print("Dana Market");
  lcd.setCursor(0,1); lcd.print("Sistem Acildi");
  delay(2000);
  resetEkran();
}

void loop() {
  // 1. PYTHON KOMUTLARINI DİNLE
  if (Serial.available() > 0) {
    String veri = Serial.readStringUntil('\n');
    veri.trim();
    komutIsle(veri);
  }

  // 2. KART OKUMA İŞLEMİ (Sadece Kayıt veya Ödeme modundaysa)
  if (mod != BOSTA) {
    // Kart var mı?
    if ( ! mfrc522.PICC_IsNewCardPresent() || ! mfrc522.PICC_ReadCardSerial()) {
      return; 
    }

    // kart okundugunda byte şekilde rfid nin id sini alma
    String okunanUID = "";
    for (byte i = 0; i < mfrc522.uid.size; i++) {
      okunanUID += String(mfrc522.uid.uidByte[i] < 0x10 ? "0" : "");
      okunanUID += String(mfrc522.uid.uidByte[i], HEX);
    }
    okunanUID.toUpperCase();
    
    // Hangi moddayız?
    if (mod == KAYIT_BEKLEME) {
      kayitTamamla(okunanUID);
    } 
    else if (mod == ODEME_BEKLEME) {
      odemeDogrula(okunanUID);
    }
    
    mfrc522.PICC_HaltA(); // Kartı durdur
  }
}

void komutIsle(String veri) {
  // Komut: REGISTER:555 (Kayıt Modunu Açar)
  if (veri.startsWith("REGISTER:")) {  // pythondan gelen ifade "register" ise kayit kismi acilir
    islemTelefon = veri.substring(9); // "555" kısmını al
    mod = KAYIT_BEKLEME;
    
    lcd.clear();
    lcd.setCursor(0,0); 
    lcd.print("Kayit: " + islemTelefon);
    lcd.setCursor(0,1); 
    lcd.print("Karti Okutunuz");
    Serial.println("INFO:Kayıt modu aktif.");
  }
  
  // Komut: CHECK:555:100.00 (Ödeme Modunu Açar) .// pythondan gelen ifade "check" ise odeme kismi acilir
  else if (veri.startsWith("CHECK:")) {  //pythondan gelen bilgilerin ayrildigi kisim indexOf belli bir ifadeden itibaren ayirir ifadeleri
    int ilk = veri.indexOf(':');
    int son = veri.lastIndexOf(':');
    if (ilk > 0 && son > ilk) {
      islemTelefon = veri.substring(ilk + 1, son);
      islemTutar = veri.substring(son + 1);
      mod = ODEME_BEKLEME;
      
      lcd.clear();
      lcd.setCursor(0,0); lcd.print(islemTutar + " TL");
      lcd.setCursor(0,1); lcd.print("Karti Okutunuz");
    }
  }
}

//  KAYIT FONKSİYONU 
void kayitTamamla(String uid) {
  int bosIndex = -1;
  int mevcutIndex = -1;

  // Önce bu numara zaten kayıtlı mı diye kontrol eder 
  for (int i = 0; i < MAX_KULLANICI; i++) {
    if (kullanicilar[i].aktif && kullanicilar[i].telefon == islemTelefon) {  // .aktif struct tan gelen uzantı
      mevcutIndex = i;
      break;
    }
    if (!kullanicilar[i].aktif && bosIndex == -1) {
      bosIndex = i; // İlk boş yeri tut
    }
  }

  // Kayıt İşlemi
  if (mevcutIndex != -1) {
    // Güncelleme
    kullanicilar[mevcutIndex].kartUID = uid;
    Serial.println("KAYIT:GUNCEL:" + islemTelefon);
    lcd.clear(); lcd.print("Kart Guncellendi");
  } 
  else if (bosIndex != -1) {
    // Yeni Kayıt
    kullanicilar[bosIndex].telefon = islemTelefon;
    kullanicilar[bosIndex].kartUID = uid;
    kullanicilar[bosIndex].aktif = true;
    Serial.println("KAYIT:YENI:" + islemTelefon);
    lcd.clear(); lcd.print("Kayit Basarili");
  } 
  else {
    // Hafıza Dolu
    Serial.println("KAYIT:DOLU");
    lcd.clear(); lcd.print("Hafiza Dolu!");
  }

  delay(2000);
  resetEkran();
}

//  ÖDEME DOĞRULAMA 
void odemeDogrula(String uid) {
  bool bulundu = false;

  for (int i = 0; i < MAX_KULLANICI; i++) {
    // 1. Telefon Eşleşiyor mu? 2. Kart ID Eşleşiyor mu?
    if (kullanicilar[i].aktif && 
        kullanicilar[i].telefon == islemTelefon &&  // kullanici kaydi, telefon ve id doğrulamasi yapıldıktan sonra odeme alir 
        kullanicilar[i].kartUID == uid) {
      bulundu = true;
      break;
    }
  }

  if (bulundu) {
    lcd.clear();
    lcd.setCursor(0,0); lcd.print("ODEME ONAYLANDI");
    Serial.println("SONUC:ONAY:" + islemTelefon);
  } else {
    lcd.clear();
    lcd.setCursor(0,0); lcd.print("HATALI KART");
    lcd.setCursor(0,1); lcd.print(islemTelefon + " ?"); // Telefona ait kart bu değil
    Serial.println("SONUC:RED:Eslesmedi");
  }
  
  delay(3000);
  resetEkran();
}

void resetEkran() {
  mod = BOSTA;
  lcd.clear();
  lcd.setCursor(0,0); lcd.print("Kasa Hazir");
}