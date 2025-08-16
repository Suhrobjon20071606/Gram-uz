# GramUz — Instagram-uslubidagi mini ijtimoiy tarmoq (Flask)

⚠️ Eslatma: Instagram’ni aynan nusxalash va uning brendi/aktivlarini ishlatish mumkin emas. Shuning uchun nomi va dizayni ozgina farq qiladi, lekin asosiy funksiyalar bor.

## Funksiyalar
- Email/parol bilan ro‘yxatdan o‘tish va kirish
- Post (rasm + sarlavha) joylash
- Lenta (feed), profil sahifasi
- Follow/Unfollow, follower/following soni
- Like/Unlike
- Izoh (comment)
- Live (beta) — hozircha placeholder
- Admin (/admin/users) — birinchi ro‘yxatdan o‘tgan foydalanuvchi admin

## Ishga tushirish
```bash
python -m venv .venv
# Windows:
# .venv\Scripts\activate
# Linux/Mac:
# source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Brauzer: http://127.0.0.1:5000

## Joylash (deploy) qisqacha
- Render/Railway: start command `python app.py`
- PythonAnywhere: manual app yoki Always-on task
- VPS: gunicorn + nginx tavsiya etiladi

## Eslatma
Efir (live) hozir demo. Gmail OAuth keyingi bosqichda qo‘shiladi.
