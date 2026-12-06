package app.audiobookwizarrd;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.FileReader;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;

/** Spracherkennung im Gerät (whisper.cpp). Das Modell wird einmal geladen und mit fester Prüfsumme geprüft;
 *  das Gehörte verlässt das Gerät nie. */
final class Whisper {
    static final class Model {
        final String name, label, file, sha256;
        final long bytes;
        Model(String name, String label, String file, long bytes, String sha256) {
            this.name = name; this.label = label; this.file = file; this.bytes = bytes; this.sha256 = sha256;
        }
        String url() { return "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/" + file; }
    }

    static final Model[] MODELS = {
        new Model("tiny", "Klein (schnell)", "ggml-tiny-q5_1.bin", 32_152_673L, "818710568da3ca15689e31a743197b520007872ff9576237bda97bd1b469c3d7"),
        new Model("base", "Mittel (empfohlen)", "ggml-base-q5_1.bin", 59_707_625L, "422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898"),
        new Model("small", "Gross (genauer, langsam)", "ggml-small-q5_1.bin", 190_085_487L, "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"),
    };
    static final String DEFAULT_MODEL = "base";

    /** Ein erkanntes Wort mit Zeiten in ms ab Beginn des Stücks. */
    static final class Word {
        final long start, end;
        final String text;
        Word(long start, long end, String text) { this.start = start; this.end = end; this.text = text; }
    }

    interface Progress { void update(int percent); }

    private static final Object LIBRARY = new Object();
    private static volatile Boolean loaded, cpuOk;
    private static volatile long handle;
    private static String handleModel;

    private Whisper() {}

    private static native long nativeInit(String path);
    private static native byte[] nativeTranscribe(long handle, float[] pcm, String lang, int threads);
    private static native void nativeAbort(long handle);
    private static native void nativeFree(long handle);

    /** Die Bibliothek ist für ARMv8.2 mit Dot-Product gebaut; ältere Prozessoren würden abstürzen statt langsamer zu laufen.
     *  Prüft nur den Prozessor; geladen wird die Bibliothek erst zum Erkennen (load), damit der Player-Status nie davon abhängt. */
    static boolean supported() {
        Boolean known = cpuOk;
        if (known != null) return known;
        boolean ok = cpuHas("asimddp") && cpuHas("fphp");
        cpuOk = ok;
        return ok;
    }

    private static boolean load() {
        if (!supported()) return false;
        Boolean known = loaded;
        if (known != null) return known;
        synchronized (LIBRARY) {
            if (loaded == null) {
                boolean ok;
                try { System.loadLibrary("abwwhisper"); ok = true; }
                catch (Throwable e) { ok = false; }
                loaded = ok;
            }
            return loaded;
        }
    }

    private static boolean cpuHas(String feature) {
        try (BufferedReader in = new BufferedReader(new FileReader("/proc/cpuinfo"))) {
            String line;
            while ((line = in.readLine()) != null) {
                if (line.startsWith("Features") && (" " + line.substring(line.indexOf(':') + 1) + " ").contains(" " + feature + " ")) return true;
            }
        } catch (Exception ignored) { /* nicht lesbar: lieber nicht laden */ }
        return false;
    }

    static Model model(String name) {
        for (Model m : MODELS) if (m.name.equals(name)) return m;
        return null;
    }

    private static SharedPreferences prefs(Context c) {
        return c.getApplicationContext().getSharedPreferences("readalong", Context.MODE_PRIVATE);
    }

    static String chosen(Context c) {
        String name = prefs(c).getString("model", DEFAULT_MODEL);
        return model(name) == null ? DEFAULT_MODEL : name;
    }

    static void choose(Context c, String name) {
        if (model(name) != null) prefs(c).edit().putString("model", name).apply();
    }

    static File dir(Context c) { return new File(c.getFilesDir(), "whisper"); }

    static File file(Context c, Model m) { return new File(dir(c), m.file); }

    /** Fertig geladen (die Grösse stimmt; die Prüfsumme wurde beim Laden geprüft). */
    static boolean installed(Context c, Model m) {
        File f = file(c, m);
        return f.isFile() && f.length() == m.bytes;
    }

    static List<String> installedNames(Context c) {
        List<String> out = new ArrayList<>();
        for (Model m : MODELS) if (installed(c, m)) out.add(m.name);
        return out;
    }

    /** Modell herunterladen und prüfen. Läuft im Hintergrund-Thread. */
    static void download(Context c, Model m, Progress progress) throws Exception {
        File d = dir(c);
        if (!d.isDirectory() && !d.mkdirs()) throw new IllegalStateException(L.t("Kein Speicherplatz für das Modell", "No storage space for the model", "Espace de stockage insuffisant pour le modèle"));
        File part = new File(d, m.file + ".part"), target = file(c, m);
        HttpURLConnection conn = (HttpURLConnection) new URL(m.url()).openConnection();
        conn.setConnectTimeout(15000);
        conn.setReadTimeout(30000);
        conn.setInstanceFollowRedirects(true);
        conn.setRequestProperty("User-Agent", "AudioBook-Wizarrd-App");
        try {
            if (conn.getResponseCode() != 200) throw new IllegalStateException(L.t("Download fehlgeschlagen (HTTP ", "Download failed (HTTP ", "Échec du téléchargement (HTTP ") + conn.getResponseCode() + ")");
            MessageDigest sha = MessageDigest.getInstance("SHA-256");
            long done = 0;
            int shown = -1;
            try (InputStream in = conn.getInputStream(); OutputStream out = new FileOutputStream(part)) {
                byte[] chunk = new byte[64 * 1024];
                int n;
                while ((n = in.read(chunk)) > 0) {
                    out.write(chunk, 0, n);
                    sha.update(chunk, 0, n);
                    done += n;
                    if (done > m.bytes) throw new IllegalStateException(L.t("Modell zu gross", "Model too large", "Modèle trop volumineux"));
                    int percent = (int) (done * 100 / m.bytes);
                    if (percent != shown) { shown = percent; progress.update(percent); }
                }
            }
            if (done != m.bytes || !Updater.hex(sha.digest()).equals(m.sha256)) throw new IllegalStateException(L.t("Prüfsumme des Modells stimmt nicht", "The model’s checksum does not match", "La somme de contrôle du modèle ne correspond pas"));
            if (!part.renameTo(target)) throw new IllegalStateException(L.t("Modell konnte nicht gespeichert werden", "The model could not be saved", "Le modèle n’a pas pu être enregistré"));
        } finally {
            conn.disconnect();
            part.delete();
        }
    }

    static void delete(Context c, Model m) {
        abort();
        synchronized (Whisper.class) {
            if (m.name.equals(handleModel)) release();
            file(c, m).delete();
        }
    }

    /** Modell laden (dauert ein paar Sekunden); bleibt geladen, bis ein anderes gewählt wird. */
    private static synchronized long open(Context c, Model m) {
        if (handle != 0 && m.name.equals(handleModel)) return handle;
        release();
        handle = nativeInit(file(c, m).getPath());
        handleModel = handle == 0 ? null : m.name;
        return handle;
    }

    static synchronized void release() {
        if (handle != 0) nativeFree(handle);
        handle = 0;
        handleModel = null;
    }

    /** Laufende Erkennung abbrechen (anderer Ort im Buch, Mitlesen geschlossen). */
    static void abort() {
        long h = handle;  // ungleich 0 nur, wenn die Bibliothek geladen ist
        if (h != 0) nativeAbort(h);
    }

    /** 16-kHz-Mono-Audio in Wörter. null bei Abbruch. Läuft im Hintergrund-Thread. */
    static synchronized List<Word> transcribe(Context c, float[] pcm, String lang) throws Exception {
        Model m = model(chosen(c));
        if (m == null || !installed(c, m)) throw new IllegalStateException(L.t("Kein Modell geladen", "No model loaded", "Aucun modèle chargé"));
        if (!load()) throw new IllegalStateException(L.t("Die Spracherkennung lässt sich auf diesem Gerät nicht starten", "Speech recognition cannot start on this device", "La reconnaissance vocale ne peut pas démarrer sur cet appareil"));
        long h = open(c, m);
        if (h == 0) throw new IllegalStateException(L.t("Das Modell lässt sich nicht öffnen", "The model cannot be opened", "Le modèle ne peut pas être ouvert"));
        int threads = Math.max(2, Math.min(4, Runtime.getRuntime().availableProcessors() - 2));
        // Sprache des Buchs (Kürzel wie «de», «nl»); unbekannt: Englisch
        byte[] raw = nativeTranscribe(h, pcm, lang != null && lang.matches("[a-z]{2}") ? lang : "en", threads);
        if (raw == null) return null;
        return parse(new String(raw, StandardCharsets.UTF_8));
    }

    static List<Word> parse(String json) throws Exception {
        JSONArray a = new JSONArray(json);
        List<Word> out = new ArrayList<>(a.length());
        for (int i = 0; i < a.length(); i++) {
            JSONArray w = a.getJSONArray(i);
            String text = w.getString(2).trim();
            if (text.isEmpty() || text.startsWith("[") && text.endsWith("]")) continue;  // [Musik] und ähnliche Marken
            out.add(new Word(w.getLong(0), w.getLong(1), text));
        }
        return out;
    }
}
