<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/banner-dark.png">
  <img src="images/banner-light.png" alt="Daily Scrum Bot. Her sabah yeni bir sayfa. Doğan güneşin altında, minik harflerle çizilmiş açık bir defter.">
</picture>

[English](README.md) | Türkçe

Bu bot kendi Notion'ınıza her gün bir sayfa ekler: bir söz, notlar, yapılacaklar listesi, ekonomi notları ve gün sonu değerlendirmesi. Son sayfada bitmeyen işler yeni sayfaya gelir; isterseniz bütçe rakamınız da gelir.

Bot yalnızca ekler. Var olan bir sayfayı, sütunu ya da yazıyı değiştirmez ve silmez. Bugünün sayfası varsa hiçbir şey yapmaz.

> **Yeni ve bu sürümüyle henüz gerçek bir Notion hesabında çalıştırılmadı.** Testler Notion'ın yerine geçen bir taklitle yapılıyor. Botun gönderdiği istekler, Notion'ın yayımladığı istek biçimiyle karşılaştırıldı. GitHub zamanlaması da henüz denenmedi. Bir sorun çıkarsa lütfen issue açın.

![Günlük sayfa: başlık, tarih, bütçe, söz, yan yana notlar ve yapılacaklar, ekonomi notları, gün sonu](images/page.tr.png)

*Temsili görsel. Botun oluşturduğu bloklardan çizildi, Notion ekran görüntüsü değildir. İşler ve rakam uydurmadır.*

## Başlangıç

Bir Notion hesabı ve [Python](https://www.python.org/downloads/) 3.11 ya da daha yenisi gerekir. Yaklaşık on dakika ayırın.

**1. Dosyaları alın.** **Code**, **Download ZIP** ile indirip açın ya da:

```
git clone https://github.com/Baths07/Notion-Daily-Scrum-Bot.git
cd Notion-Daily-Scrum-Bot
```

Bu klasörde bir terminal açın ve gerekenleri kurun:

```
python -m pip install -r requirements.txt
```

Hiçbir şey bağlamadan sayfayı görmek için: `python -m scrumbot run --dry-run`

**2. Notion'da bir bağlantı oluşturun.** Çalışma alanının sahibi olmanız gerekir. Kendi kişisel alanınızda zaten sahipsiniz.

1. [app.notion.com/developers/connections](https://app.notion.com/developers/connections) adresini açın ve **New connection** düğmesine basın.
2. Bir ad verin, **API token** seçin ve oluşturun.
3. **Configuration** sekmesinde içerik okuma, güncelleme ve ekleme izinlerini açın. Token'ı kopyalayın.

**3. Ona tek bir sayfa verin.** Notion'da boş bir sayfa açın, örneğin "Günlük". Sayfanın **•••** menüsünden **Connections**, **Add connection** yolunu izleyip bağlantınızı seçin. Bağlantı yalnızca bu sayfayı ve içindekileri görür. Sonra **Share**, **Copy link** ile bağlantı adresini kopyalayın. Notion'ı Türkçe kullanıyorsanız menü adları Türkçe görünür.

**4. Kurulumu çalıştırın.** Dili, saat diliminizi, token'ı ve sayfanın adresini sorar. Token yapıştırırken ekranda görünmez.

```
python -m scrumbot setup
```

Dil sorusuna `tr`, saat dilimi sorusuna `Europe/Istanbul` yazın. Kurulum, sayfanızda "Günlük notlar" adlı bir veritabanı oluşturur ve yanıtları `.env` dosyasına kaydeder. Token'ınız bu dosyada durur, kimseyle paylaşmayın.

**5. İlk sayfayı oluşturun.**

```
python -m scrumbot run
```

Burada durup bu satırı her sabah kendiniz çalıştırabilirsiniz. Kendiliğinden olsun isterseniz devam edin.

## GitHub ile her gün kendiliğinden

**6. Kopyanızı özel bir depoya koyun.** GitHub'da yeni, boş ve özel (private) bir depo açın. Sonra klonladığınız klasörde:

```
git remote set-url origin https://github.com/ADINIZ/DEPONUZ.git
git add config.toml .github/workflows/daily.yml
git commit -m "Ayarlarım"
git push -u origin main
```

ZIP indirdiyseniz önce git ile klonlayın, `.env`, `config.toml` ve `.github/workflows/daily.yml` dosyalarınızı yeni klasöre kopyalayın.

Özel depo daha iyidir, çünkü `config.toml` içinde kendi işleriniz yazabilir. Herkese açık bir deponun fork'u her zaman herkese açıktır. Ayrıca GitHub, fork'larda zamanlamayı siz **Actions** sekmesinden açana kadar başlatmaz.

**7. Gizli değerleri ekleyin.** Deponuzda **Settings**, **Secrets and variables**, **Actions**, **New repository secret** yolunu izleyin. Yazacağınız değerleri kurulum ekrana yazdı.

| Ad | Değer |
|---|---|
| `NOTION_TOKEN` | 2. adımdaki token |
| `DATABASE_ID` | kurulumun yazdığı kimlik. `.env` içinde de var |

**8. Deneyin.** **Actions**, **daily page**, **Run workflow** yolunu izleyin. Bugünün sayfası zaten varsa kayıtta bu yazar ve hiçbir şey değişmez.

**Ne zaman çalışır?** Sizin saatinizle 05.17 civarında. Kurulum, saat diliminizi `.github/workflows/daily.yml` dosyasına yazdı; o satır olmasa GitHub UTC'ye göre sayar. Saati değiştirmek için `cron: "17 5 * * *"` satırını düzenleyin: önce dakika, sonra saat. GitHub yoğunsa geç başlatabilir, bir çalışmayı atlayabilir. Kaçan gün sonradan tamamlanmaz.

**Kendiliğinden kapanabilir.** GitHub, herkese açık depolarda 60 gün hareket olmazsa zamanlamayı kapatır. Yeniden açmak için **Actions**, **daily page**, **Enable workflow** yolunu izleyin.

Gizli değerler yoksa iş akışı sessizce biter ve hiçbir şey yapmaz.

## Kendinize göre ayarlayın

Her şey [config.toml](config.toml) dosyasında; her ayarın üstünde İngilizce kısa bir açıklama var. Değişiklikten sonra `python -m scrumbot run --dry-run` ile bakın, sonra dosyayı commit edip gönderin.

| Bunu yapmak için | Bunu değiştirin |
|---|---|
| Türkçe ya da İngilizce sayfa | `language` |
| Başka bir başlık | `title = "{dd}.{mm}.{yy} Günlük notlar"` |
| Bölüm çıkarmak ya da sıralamak | `sections`. Kendi `[ ]` içindeki iki ad yan yana durur |
| Her gün aynı işler | `todos = ["Çiçekleri sula"]` |
| Her gün boş listeyle başlamak | `carry_unfinished = false` |
| Kendi sözleriniz | `quotes/tr.txt`, her satırda bir `söz \| kişi` |
| Kendi günlük cümleniz | `inspiration` listesini doldurun, `sections` içine `"inspiration"` ekleyin |
| Başka bölüm adları | [scrumbot/labels.py](scrumbot/labels.py) |

**Taşınan işler** son 7 gündeki en yeni sayfanızdan kopyalanır, en çok 40 tane. Eski sayfa yalnızca okunur. İç içe işler tek bir düz listeye dönüşür.

**Bütçe.** `budget = true` yapın ve kurulumu bir kez daha çalıştırın. Size sorduktan sonra tek bir sayı sütunu ekler: "Toplam Bütçe". Rakamı herhangi bir günlük sayfaya yazın. Her yeni sayfa, rakam yazılı en yeni önceki sayfadaki değerle başlar.

**Zaten bir veritabanınız varsa.** Kurulumdan önce kimliğini `.env` dosyasına `DATABASE_ID` olarak yazın ve bağlantıya erişim verin. Bir başlık ve bir tarih sütunu gerekir. Birden çok tarih sütunu varsa doğru adı `[columns]` altına yazın.

**Bu botun eski sürümünden geliyorsanız.** `NOTION_TOKEN`, `DATABASE_ID`, `WEEKLY_DATABASE_ID` ve `PARENT_PAGE_ID` adları hâlâ geçerli. `WEEKLY_DATABASE_ID` doluysa ve `budget` açıksa rakamın kaynağı o veritabanı olarak kalır: rakamı günlük sayfaya değil, oraya yazın.

## Komutlar

| Komut | Ne yapar |
|---|---|
| `python -m scrumbot setup` | Notion'ınızı bağlar. Tekrarlamak güvenlidir |
| `python -m scrumbot doctor` | Ayarları, token'ı, erişimi ve sütunları denetler. Hiçbir şeyi değiştirmez |
| `python -m scrumbot run` | Yoksa bugünün sayfasını oluşturur |
| `python -m scrumbot run --dry-run` | Sayfayı buraya yazar. Ağa bağlanmaz |

Botun kendi mesajları İngilizcedir. Bir şey ters giderse ne yapmanız gerektiğini yazar ve 1 çıkış koduyla biter; GitHub da çalışmayı başarısız olarak gösterir.

## Maliyet ve sınırlar

- Bot ücretsizdir ve Notion API'si için ücretli plan gerekmez. Bir çalışma birkaç istek gönderir, son sayfayı okumak için birkaç tane daha ekler.
- GitHub Actions herkese açık depolarda ücretsizdir. Özel depoların [aylık bir kotası](https://docs.github.com/en/billing/concepts/product-billing/github-actions) vardır; bu iş günde bir kez çalışır.
- Notlarınız yalnızca Notion'a gider. GitHub iki gizli değeri saklar; kayıtlarda sayfa bağlantısı ya da sayfanızdan bir yazı görünmez.
- "Bugünün sayfası", aynı veritabanında bugünün tarihini taşıyan kayıttır. Önce siz elle açarsanız bot ona dokunmaz ve yenisini eklemez.
- Bir veritabanında birden çok veri kaynağı varsa bot ilkini kullanır.

## Sorun giderme

| Mesaj | Ne yapmalı |
|---|---|
| `NOTION_TOKEN is not set` | Kurulumu çalıştırın. GitHub'da gizli değerin adını kontrol edin |
| `Notion does not accept the token` | Token'ı **Configuration** sekmesinden yeniden kopyalayıp kurulumu çalıştırın |
| `Notion cannot find the parent page` ya da `the daily database` | Bağlantının erişimi yok. 3. adımı tekrarlayın |
| `The connection is not allowed to do this` | **Configuration** sekmesinde okuma, güncelleme ve ekleme izinlerini açın |
| `I cannot find a page ID in that` | **Share**, **Copy link** ile aldığınız adresi yapıştırın |
| `I cannot tell which date column` | `doctor` ile sütunlarınızı görün, adı `[columns]` altına yazın |
| `config.toml: unknown setting` | `config.toml` içinde yazım hatası var |
| `config.toml: ... is not a timezone` | `Europe/Istanbul` gibi bir ad kullanın |
| `Notion has a problem right now` | Daha sonra yeniden çalıştırın. Önce bugünün sayfasını arar |
| `No module named 'notion_client'` | Aynı `python` ile `python -m pip install -r requirements.txt` çalıştırın |
| Sayfada dünün tarihi var | `config.toml` içinde `timezone` ayarını düzeltin |

## Katkı ve güvenlik

[CONTRIBUTING.md](CONTRIBUTING.md) dosyasına bakın. Token sızdıysa ya da bir güvenlik sorunu bulduysanız [SECURITY.md](SECURITY.md) dosyasını okuyun.

## Lisans

[MIT](LICENSE). Yapan: [Batuhan Odabaşoğlu](https://batuhanodabasoglu.com). Bu proje Notion tarafından yapılmadı ve onaylanmadı.
