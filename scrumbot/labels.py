"""Every word the bot writes into Notion, in each language."""

LABELS = {
    "en": {
        "title": "{weekday}, {day} {month} {year}",
        "weekdays": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "months": ["January", "February", "March", "April", "May", "June", "July",
                   "August", "September", "October", "November", "December"],
        "note": "Notes",
        "todo": "To do",
        "money": "Money notes",
        "inspiration": "A line to keep",
        "review": "End of day",
        "review_question": "What went well? What could be better tomorrow?",
        # Database and column names used by setup
        "database": "Daily notes",
        "name": "Name",
        "date": "Date",
        "budget": "Total budget",
    },
    "tr": {
        "title": "{day} {month} {year}, {weekday}",
        "weekdays": ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"],
        "months": ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
                   "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"],
        "note": "Günün notu",
        "todo": "Yapılacaklar",
        "money": "Ekonomi notları",
        "inspiration": "Aklımda kalsın",
        "review": "Gün sonu",
        "review_question": "Neler iyi gitti? Yarın ne daha iyi olabilir?",
        "database": "Günlük notlar",
        "name": "Ad",
        "date": "Tarih",
        "budget": "Toplam Bütçe",
    },
}
