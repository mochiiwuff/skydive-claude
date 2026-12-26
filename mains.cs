// mains.exe : yeux et mains de l'app. Un ordre par ligne sur stdin (champs separes par des tabulations),
// une ou plusieurs lignes de reponse, puis "." seul.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Automation;
using System.Windows.Automation.Text;
using Windows.Graphics.Imaging;
using Windows.Media.Ocr;
using Windows.Security.Cryptography;

static class Mains
{
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h, int i);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr FindWindow(string c, string t);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] static extern void SwitchToThisWindow(IntPtr h, bool alt);
    [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr c);
    [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(POINT p);
    [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint f);
    [DllImport("user32.dll")] static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] static extern bool GetCursorPos(out POINT p);
    [DllImport("user32.dll", SetLastError = true)] static extern uint SendInput(uint n, INPUT[] i, int cb);
    [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h, int a, out int v, int n);

    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int t, uint f);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern IntPtr MonitorFromWindow(IntPtr h, uint f);
    delegate bool SurEcran(IntPtr m, IntPtr dc, IntPtr r, IntPtr p);
    [DllImport("user32.dll")] static extern bool EnumDisplayMonitors(IntPtr dc, IntPtr zone, SurEcran f, IntPtr p);
    [DllImport("user32.dll")] static extern bool IsZoomed(IntPtr h);
    [DllImport("user32.dll")] static extern bool GetMonitorInfo(IntPtr m, ref MONITORINFO i);
    [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsWindow(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint c);
    [DllImport("winmm.dll")] static extern uint timeBeginPeriod(uint ms);
    [StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }
    [StructLayout(LayoutKind.Sequential)] struct MONITORINFO { public int cb; public RECT ecran, utile; public uint f; }

    [StructLayout(LayoutKind.Sequential)] struct POINT { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)] struct MOUSEINPUT { public int dx, dy; public uint data, flags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Sequential)] struct KEYBDINPUT { public ushort vk, scan; public uint flags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Explicit)] struct U { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
    [StructLayout(LayoutKind.Sequential)] struct INPUT { public uint type; public U u; }

    static readonly string[] Jamais = {
        "1password", "bitwarden", "keepass", "lastpass", "dashlane", "nordpass", "protonpass", "proton pass",
        "enpass", "roboform", "credentialuibroker", "consent"
    };
    static readonly HashSet<ControlType> Cliquables = new HashSet<ControlType> {
        ControlType.Button, ControlType.Hyperlink, ControlType.Edit, ControlType.ComboBox, ControlType.CheckBox,
        ControlType.RadioButton, ControlType.MenuItem, ControlType.TabItem, ControlType.ListItem, ControlType.TreeItem,
        ControlType.SplitButton, ControlType.DataItem, ControlType.Slider
    };
    static readonly Dictionary<string, ushort> Touches = new Dictionary<string, ushort> {
        {"entree",0x0D},{"echap",0x1B},{"tab",0x09},{"espace",0x20},{"haut",0x26},{"bas",0x28},{"gauche",0x25},{"droite",0x27},
        {"page_haut",0x21},{"page_bas",0x22},{"debut",0x24},{"fin",0x23},{"retour",0x08},{"f2",0x71},{"f5",0x74},{"f11",0x7A},
        {"lecture",0xB3},{"suivant",0xB0},{"precedent",0xB1},{"son_plus",0xAF},{"son_moins",0xAE},{"muet",0xAD},
        {"ctrl",0x11},{"maj",0x10},{"alt",0x12},{"a",0x41},{"b",0x42},{"c",0x43},{"d",0x44},{"e",0x45},{"i",0x49},{"k",0x4B},{"m",0x4D},{"o",0x4F},{"p",0x50},{"u",0x55},{"f",0x46},{"l",0x4C},{"s",0x53},{"t",0x54},
        {"v",0x56},{"w",0x57},{"x",0x58},{"y",0x59},{"z",0x5A},{"n",0x4E},{"r",0x52},{"plus",0xBB},{"moins",0xBD},{"suppr",0x2E},{"g",0x47},{"h",0x48},{"j",0x4A},{"win",0x5B},
        {"0",0x30},{"1",0x31},{"2",0x32},{"3",0x33},{"4",0x34},{"5",0x35},{"6",0x36},{"7",0x37},{"8",0x38},{"9",0x39}
    };

    static List<AutomationElement> elements = new List<AutomationElement>();
    static IntPtr fenetre; static int lecture;
    static readonly Dictionary<string, DateTime> muettes = new Dictionary<string, DateTime>();
    static TextWriter o;

    [MTAThread]
    static void Main()
    {
        try { SetProcessDpiAwarenessContext(new IntPtr(-4)); } catch { }
        timeBeginPeriod(1);
        o = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false));
        var e = new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false));
        string l;
        while ((l = e.ReadLine()) != null)
        {
            var a = l.Split('\t');
            try
            {
                switch (a[0])
                {
                    case "voir": Voir(int.Parse(a[1]), a.Length > 2 ? a[2] : "", a.Length > 3 && a[3] == "1"); break;
                    case "ou": Ou(El(a)); break;
                    case "clic": Clic(El(a)); break;
                    case "ecris": Ecris(El(a), a[3], a[4] == "1"); break;
                    case "touche": Combo(a[1]); break;
                    case "vise": Vise(a[1], a[2], a.Length > 4 ? El(new[] { "", a[3], a[4] }) : null); break;
                    case "dicte": Dicte(a[1], a[2] == "1", a[3] == "1"); break;
                    case "lire": Lire(); break;
                    case "barre": Barre(); break;
                    case "devant": Premier(); break;
                    case "tape": if (!DansMenu(GetForegroundWindow())) throw new Exception("le menu Démarrer est fermé"); fenetre = GetForegroundWindow(); Texte(a[1]); o.WriteLine("OK"); break;
                    case "resultats": Resultats(); break;
                    case "quittemenu": if (DansMenu(GetForegroundWindow())) Combo2("echap"); o.WriteLine("OK"); break;
                    case "foyer": Foyer(); break;
                    case "va": Va(new IntPtr(long.Parse(a[1]))); break;
                    case "onglet": Onglet(a[1]); break;
                    case "page": Page(); break;
                    case "fenetre": Fenetre(int.Parse(a[1]), a[2], long.Parse(a[3])); break;
                    case "volume": o.WriteLine("V\t" + Son.Regle(a[1], a[2])); break;
                    case "defile": Defile(a[1] == "haut" ? 1 : -1, int.Parse(a[2])); break;
                    default: o.WriteLine("ERR\tordre inconnu"); break;
                }
            }
            catch (ElementNotAvailableException) { o.WriteLine("ERR\tl'élément a disparu"); }
            catch (Exception x) { o.WriteLine("ERR\t" + Net(x.Message, 200)); }
            o.WriteLine("."); o.Flush();
        }
    }

    static string Net(string s, int n)
    {
        s = (s ?? "").Replace('\r', ' ').Replace('\n', ' ').Replace('\t', ' ').Trim();
        return s.Length <= n ? s : s.Substring(0, n);
    }

    static AutomationElement El(string[] a)
    {
        int i = int.Parse(a[2]);
        if (int.Parse(a[1]) != lecture || i < 0 || i >= elements.Count) throw new Exception("numéro périmé");
        return elements[i];
    }

    class Fen { public IntPtr H; public string Proc, Titre; public bool Min, Fille; }

    // Fenetres visibles, de la plus haute a la plus basse.
    static List<Fen> Toutes(int moi)
    {
        var l = new List<Fen>();
        EnumWindows((w, _) =>
        {
            if (!IsWindowVisible(w) || (GetWindowLong(w, -20) & 0x80) != 0) return true;
            bool min = IsIconic(w); int cache;
            if (!min && DwmGetWindowAttribute(w, 14, out cache, 4) == 0 && cache != 0) return true;
            var s = new StringBuilder(512); GetWindowText(w, s, 512); if (s.Length == 0) return true;
            uint pid; GetWindowThreadProcessId(w, out pid); if (pid == moi) return true;
            string p = "?"; try { p = Process.GetProcessById((int)pid).ProcessName; } catch { }
            if (p == "explorer" && s.ToString() == "Program Manager") return true;
            l.Add(new Fen { H = w, Proc = p, Titre = s.ToString(), Min = min, Fille = GetWindow(w, 4) != IntPtr.Zero });
            return true;
        }, IntPtr.Zero);
        return l;
    }

    // L'app Claude est ignoree : ses demandes d'autorisation doivent rester a l'utilisateur.
    static Fen Dessus(IEnumerable<Fen> l, string cherche)
    {
        return l.FirstOrDefault(f => !f.Min && !f.Proc.Equals("claude", StringComparison.OrdinalIgnoreCase)
            && (cherche == "" || f.Titre.IndexOf(cherche, StringComparison.OrdinalIgnoreCase) >= 0));
    }

    static void Voir(int moi, string cherche, bool image)
    {
        var toutes = Toutes(moi); var d = Dessus(toutes, cherche);
        IntPtr h = d == null ? IntPtr.Zero : d.H; string titre = d == null ? "" : d.Titre, proc = d == null ? "" : d.Proc;
        lecture++; elements = new List<AutomationElement>(); fenetre = h;
        o.WriteLine("F\t" + lecture + "\t" + Net(proc, 60) + "\t" + Net(titre, 160) + Cadre(h));
        foreach (var f in toutes) o.WriteLine("W\t" + f.H.ToInt64() + "\t" + Net(f.Proc, 60) + "\t" + Net(f.Titre, 120) + "\t" + (f.Min ? "1" : "0") + "\t" + (f.Fille ? "1" : "0"));
        if (h == IntPtr.Zero) return;
        if (Jamais.Any(x => (proc + " " + titre).IndexOf(x, StringComparison.OrdinalIgnoreCase) >= 0)) { o.WriteLine("INTERDIT"); return; }

        // Steam met plus d'une seconde a repondre qu'il n'a rien a dire : on ne lui redemande pas a chaque fois.
        if (image) muettes[proc] = DateTime.Now.AddSeconds(90);
        DateTime jusque; if (muettes.TryGetValue(proc, out jusque) && DateTime.Now < jusque) return;
        AutomationElementCollection els = null;
        for (int essai = 0; essai < 2; essai++)
        {
            var chrono = Stopwatch.StartNew();
            els = Trouve(h);
            if (els.Count > 8) break;
            if (essai == 1 || chrono.ElapsedMilliseconds > 500) { if (chrono.ElapsedMilliseconds > 300) muettes[proc] = DateTime.Now.AddSeconds(90); break; }
            Thread.Sleep(200);
        }
        string avant = "";
        foreach (AutomationElement x in els)
        {
            var c = x.Cached; var t = c.ControlType; var r = c.BoundingRectangle;
            if (r.IsEmpty || r.Width < 3 || r.Height < 3) continue;
            bool clic = Cliquables.Contains(t);
            if (!clic && t != ControlType.Text && t != ControlType.Document) continue;
            string nom = Net(c.Name, 160), val = ""; object v;
            if (!c.IsPassword && (t == ControlType.Edit || t == ControlType.ComboBox || t == ControlType.Slider)
                && x.TryGetCachedPattern(ValuePattern.Pattern, out v)) val = Net(((ValuePattern)v).Cached.Value, 200);
            if ((t == ControlType.CheckBox || t == ControlType.MenuItem) && x.TryGetCachedPattern(TogglePattern.Pattern, out v)) val = ((TogglePattern)v).Cached.ToggleState == ToggleState.On ? "coché" : "décoché";
            if (nom == "" && val == "" && t != ControlType.Edit) continue;
            if (t == ControlType.Text && avant.Contains(nom)) continue;
            avant = nom;
            int id = -1; if (clic) { id = elements.Count; elements.Add(x); }
            o.WriteLine("E\t" + id + "\t" + t.ProgrammaticName.Substring(12) + "\t" + nom + "\t" + val + "\t" + (c.IsPassword ? "1" : "0")
                + "\t" + (int)(r.X + r.Width / 2) + "\t" + (int)(r.Y + r.Height / 2) + "\t" + (int)r.Width + "\t" + (int)r.Height);
        }
    }

    static AutomationElementCollection Trouve(IntPtr h)
    {
        var cr = new CacheRequest { TreeScope = TreeScope.Element, AutomationElementMode = AutomationElementMode.Full };
        cr.Add(AutomationElement.NameProperty); cr.Add(AutomationElement.ControlTypeProperty);
        cr.Add(AutomationElement.IsPasswordProperty); cr.Add(AutomationElement.BoundingRectangleProperty);
        cr.Add(ValuePattern.Pattern); cr.Add(ValuePattern.ValueProperty); cr.Add(TogglePattern.Pattern); cr.Add(TogglePattern.ToggleStateProperty);
        using (cr.Activate())
            return AutomationElement.FromHandle(h).FindAll(TreeScope.Descendants, new AndCondition(
                new PropertyCondition(AutomationElement.IsControlElementProperty, true),
                new PropertyCondition(AutomationElement.IsOffscreenProperty, false)));
    }

    static void Ou(AutomationElement x)
    {
        var r = x.Current.BoundingRectangle;
        if (r.IsEmpty) throw new Exception("l'élément n'est plus visible");
        o.WriteLine("P\t" + (int)(r.X + r.Width / 2) + "\t" + (int)(r.Y + r.Height / 2) + "\t" + (int)r.Width + "\t" + (int)r.Height + "\t" + (Geste(x) != null ? "direct" : "souris"));
    }

    static void Devant() { if (GetForegroundWindow() != fenetre && !Avance(fenetre)) throw new Exception("la fenêtre n'a pas voulu passer devant"); }

    static bool Avance(IntPtr h)
    {
        for (int essai = 0; essai < 2; essai++)
        {
            if (essai == 0) SwitchToThisWindow(h, true);
            else { Envoie(Cle(0x12, 0), Cle(0x12, 2)); SetForegroundWindow(h); }  // Alt leve le refus de Windows de changer de fenetre
            for (int i = 0; i < 25; i++) { if (GetForegroundWindow() == h) return true; Thread.Sleep(10); }
        }
        return false;
    }

    static void Va(IntPtr h)
    {
        if (!IsWindow(h)) throw new Exception("cette fenêtre a été fermée");
        if (IsIconic(h)) ShowWindow(h, 9);
        if (!Avance(h)) throw new Exception("la fenêtre n'a pas voulu passer devant");
        o.WriteLine("OK\tdevant");
    }

    // Action directe de l'element, sans la souris ; null s'il faut vraiment cliquer.
    static Action Geste(AutomationElement x)
    {
        object p; var type = x.Current.ControlType;
        if (type == ControlType.Edit) return x.SetFocus;
        // Sur une ligne de liste, le clic direct ouvre, selectionne ou ne fait rien selon les applis : la souris, elle, clique.
        if (type == ControlType.ListItem || type == ControlType.DataItem) return null;
        if (x.TryGetCurrentPattern(InvokePattern.Pattern, out p)) return ((InvokePattern)p).Invoke;
        if (x.TryGetCurrentPattern(TogglePattern.Pattern, out p)) return ((TogglePattern)p).Toggle;
        if (x.TryGetCurrentPattern(SelectionItemPattern.Pattern, out p)) return ((SelectionItemPattern)p).Select;
        if (x.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out p))
        {
            var ec = (ExpandCollapsePattern)p;
            return () => { if (ec.Current.ExpandCollapseState == ExpandCollapseState.Collapsed) ec.Expand(); else ec.Collapse(); };
        }
        return null;
    }

    static void Clic(AutomationElement x)
    {
        o.WriteLine(Direct(x) ? "OK\tdirect" : "SOURIS");
    }
    static bool Direct(AutomationElement x)
    {
        var faire = Geste(x); if (faire == null) return false;
        if (x.Current.ControlType == ControlType.Edit) Devant();
        Exception err = null;
        // Invoke bloque tant qu'une boite de dialogue ouverte par le clic reste a l'ecran.
        var t = new Thread(() => { try { faire(); } catch (Exception e) { err = e; } }) { IsBackground = true };
        t.Start(); t.Join(1200);
        return err == null;
    }

    static string Cadre(IntPtr h) { RECT r; GetWindowRect(h, out r); return "\t" + r.L + "\t" + r.T + "\t" + (r.R - r.L) + "\t" + (r.B - r.T); }

    // trajet : "ms,x,y;ms,x,y;..." calcule par souris.py. Le clic part au dernier point.
    static string ProcDe(IntPtr h) { uint pid; GetWindowThreadProcessId(h, out pid); try { return Process.GetProcessById((int)pid).ProcessName; } catch { return "?"; } }
    static bool DansMenu(IntPtr h) { return new[] { "searchhost", "startmenuexperiencehost", "searchapp" }.Contains(ProcDe(h).ToLowerInvariant()); }
    static bool DansBarre(IntPtr h) { var s = new StringBuilder(64); GetClassName(h, s, 64); return s.ToString() == "Shell_TrayWnd" || s.ToString() == "Shell_SecondaryTrayWnd"; }

    static void Bouton(AutomationElement x)
    {
        var c = x.Current; var r = c.BoundingRectangle; if (r.IsEmpty || r.Width < 3 || c.IsOffscreen || c.Name == "") return;
        o.WriteLine("B\t" + Net(c.Name, 120) + "\t" + (int)(r.X + r.Width / 2) + "\t" + (int)(r.Y + r.Height / 2) + "\t" + (int)r.Width + "\t" + (int)r.Height + "\t" + Net(c.AutomationId, 80));
    }
    static void Barre()
    {
        var h = FindWindow("Shell_TrayWnd", null); if (h == IntPtr.Zero) return;
        foreach (AutomationElement x in AutomationElement.FromHandle(h).FindAll(TreeScope.Descendants, new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Button)))
            if (x.Current.ClassName.StartsWith("Taskbar.") || x.Current.AutomationId == "StartButton") Bouton(x);
    }
    static void Resultats()
    {
        var h = GetForegroundWindow(); if (!DansMenu(h)) return;
        foreach (AutomationElement x in AutomationElement.FromHandle(h).FindAll(TreeScope.Descendants, new OrCondition(
            new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.ListItem), new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Button)))) try { Bouton(x); } catch (ElementNotAvailableException) { }
    }
    static void Premier()
    {
        var h = GetForegroundWindow(); var s = new StringBuilder(512); GetWindowText(h, s, 512);
        o.WriteLine("D\t" + Net(ProcDe(h), 60) + "\t" + Net(s.ToString(), 160) + "\t" + h.ToInt64());
    }
    static void Foyer()
    {
        var f = AutomationElement.FocusedElement; if (f == null) return; var r = f.Current.BoundingRectangle; if (r.IsEmpty) return;
        o.WriteLine("R\t" + (int)(r.X + r.Width / 2) + "\t" + (int)(r.Y + r.Height / 2) + "\t" + (int)r.Width + "\t" + (int)r.Height);
    }

    // mode « barre » : la barre des taches ou le menu Demarrer, et rien d'autre.
    // Vrai si un clic a cet endroit tombe sur l'element, et pas sur ce qui le recouvre.
    static bool Dessous(System.Windows.Rect r, POINT pt)
    {
        try
        {
            var d = AutomationElement.FromPoint(new System.Windows.Point(pt.X, pt.Y)).Current.BoundingRectangle;
            return d.IsEmpty || (d.X >= r.X - 6 && d.Y >= r.Y - 6 && d.Right <= r.Right + 6 && d.Bottom <= r.Bottom + 6);
        }
        catch { return true; }
    }

    static void Vise(string trajet, string mode, AutomationElement cible)
    {
        if (mode != "barre") Devant(); var pt = new POINT(); var h = Stopwatch.StartNew();
        foreach (var e in trajet.Split(';'))
        {
            var v = e.Split(','); int ms = int.Parse(v[0]); pt.X = int.Parse(v[1]); pt.Y = int.Parse(v[2]);
            while (h.ElapsedMilliseconds < ms) Thread.Sleep(1);
            SetCursorPos(pt.X, pt.Y);
        }
        if (mode == "survol") { o.WriteLine("OK\tsurvol"); return; }
        Thread.Sleep(25);
        if (cible != null)
        {
            // La page a pu bouger pendant le trajet : on suit l'element au lieu de cliquer dans le vide.
            var r = cible.Current.BoundingRectangle;
            if (r.IsEmpty) throw new Exception("l'élément a disparu");
            if (!r.Contains(pt.X, pt.Y)) { pt.X = (int)(r.X + r.Width / 2); pt.Y = (int)(r.Y + r.Height / 2); SetCursorPos(pt.X, pt.Y); Thread.Sleep(25); }
            if (mode == "simple" && !Dessous(r, pt) && Direct(cible)) { o.WriteLine("OK\tdirect"); return; }
        }
        var sous = GetAncestor(WindowFromPoint(pt), 2);
        if (mode == "barre" ? !DansBarre(sous) && !DansMenu(sous) : sous != fenetre) throw new Exception("une autre fenêtre est devant");
        uint bas = mode == "droit" ? 8u : 2u, haut = mode == "droit" ? 16u : 4u;
        for (int i = 0; i < (mode == "double" ? 2 : 1); i++) { if (i > 0) Thread.Sleep(70); Envoie(Souris(bas, 0)); Thread.Sleep(45); Envoie(Souris(haut, 0)); }
        o.WriteLine("OK\tsouris");
    }

    // confiance : fenetre lue par l'image, elle ne dit pas quel champ est actif.
    static void Dicte(string b64, bool remplace, bool confiance)
    {
        Devant(); var f = AutomationElement.FocusedElement;
        if (f == null || f.Current.IsPassword) throw new Exception("champ de mot de passe");
        var t = f.Current.ControlType;
        if (!confiance && t != ControlType.Edit && t != ControlType.Document && t != ControlType.ComboBox && !f.Current.IsKeyboardFocusable) throw new Exception("aucun champ de texte n'est actif");
        if (remplace) { Combo2("ctrl+a"); Thread.Sleep(20); }
        Texte(b64); o.WriteLine("OK\tecrit");
    }
    static void Texte(string b64)
    {
        string s = Encoding.UTF8.GetString(Convert.FromBase64String(b64)); var l = new List<INPUT>();
        s = s.Replace("\n", " ").Replace("\r", "");
        // Lettre par lettre, comme au clavier ; un long texte part par paquets pour finir en une seconde et demie.
        int paquet = Math.Max(1, s.Length / 90);
        for (int i = 0; i < s.Length; i += paquet)
        {
            if (GetForegroundWindow() != fenetre) throw new Exception(i == 0 ? "la fenêtre a changé" : "frappe interrompue, la fenêtre a changé en route");
            l.Clear(); foreach (char c in s.Substring(i, Math.Min(paquet, s.Length - i))) { l.Add(Uni(c, 4)); l.Add(Uni(c, 6)); }
            Envoie(l.ToArray()); Thread.Sleep(14);
        }
    }

    // Lecture du texte dans l'image de la fenetre, pour les applis qui n'en donnent pas (Steam, Blender...).
    static OcrEngine ocr;
    static void Lire()
    {
        if (ocr == null) ocr = OcrEngine.TryCreateFromLanguage(new Windows.Globalization.Language("fr-FR")) ?? OcrEngine.TryCreateFromUserProfileLanguages();
        if (ocr == null) throw new Exception("la lecture d'image de Windows n'est pas installée");
        RECT r; GetWindowRect(fenetre, out r); int w = r.R - r.L, h = r.B - r.T;
        if (w < 60 || h < 40) return;
        byte[] octets;
        using (var b = new Bitmap(w, h, PixelFormat.Format32bppArgb))
        {
            using (var g = Graphics.FromImage(b)) { var dc = g.GetHdc(); PrintWindow(fenetre, dc, 2); g.ReleaseHdc(dc); }
            var d = b.LockBits(new Rectangle(0, 0, w, h), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
            octets = new byte[d.Stride * h]; Marshal.Copy(d.Scan0, octets, 0, octets.Length); b.UnlockBits(d);
        }
        using (var image = SoftwareBitmap.CreateCopyFromBuffer(CryptographicBuffer.CreateFromByteArray(octets), BitmapPixelFormat.Bgra8, w, h, BitmapAlphaMode.Ignore))
        {
            var op = ocr.RecognizeAsync(image);
            for (int i = 0; op.Status == Windows.Foundation.AsyncStatus.Started && i < 1500; i++) Thread.Sleep(2);
            if (op.Status != Windows.Foundation.AsyncStatus.Completed) throw new Exception("lecture d'image trop longue");
            foreach (var l in op.GetResults().Lines)
            {
                // Un grand blanc separe deux boutons cote a cote que la lecture a mis sur la meme ligne.
                string t = ""; double x0 = 0, y0 = 0, x1 = 0, y1 = 0;
                foreach (var m in l.Words)
                {
                    var q = m.BoundingRect;
                    if (t != "" && q.X - x1 > Math.Max(9, 0.75 * (y1 - y0))) { Vu(r, t, x0, y0, x1, y1); t = ""; }
                    if (t == "") { x0 = q.X; y0 = q.Y; y1 = q.Y + q.Height; t = m.Text; }
                    else { t += " " + m.Text; y0 = Math.Min(y0, q.Y); y1 = Math.Max(y1, q.Y + q.Height); }
                    x1 = q.X + q.Width;
                }
                if (t != "") Vu(r, t, x0, y0, x1, y1);
            }
        }
    }
    static void Vu(RECT r, string t, double x0, double y0, double x1, double y1)
    {
        if (t.Count(char.IsLetterOrDigit) < 2) return;
        o.WriteLine("O\t" + (int)(r.L + (x0 + x1) / 2) + "\t" + (int)(r.T + (y0 + y1) / 2) + "\t" + (int)(x1 - x0) + "\t" + (int)(y1 - y0) + "\t" + Net(t, 160));
    }

    // Onglet de navigateur dont le titre contient ces mots. On ne descend pas dans les pages, ce serait lent.
    static readonly string[] Navigateurs = { "chrome", "msedge", "firefox", "librewolf", "brave", "opera", "vivaldi", "duckduckgo" };
    static void Onglet(string cherche)
    {
        var mots = Plat(cherche).Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries); var h = Stopwatch.StartNew();
        foreach (var f in Toutes(0).Where(x => Navigateurs.Contains(x.Proc.ToLowerInvariant())))
        {
            var pile = new Queue<AutomationElement>(); pile.Enqueue(AutomationElement.FromHandle(f.H));
            while (pile.Count > 0 && h.ElapsedMilliseconds < 1500)
            {
                foreach (AutomationElement x in pile.Dequeue().FindAll(TreeScope.Children, Condition.TrueCondition))
                {
                    var t = x.Current.ControlType; if (t == ControlType.Document) continue;
                    if (t != ControlType.TabItem) { pile.Enqueue(x); continue; }
                    string n = Plat(x.Current.Name); if (!mots.All(m => n.Contains(m))) continue;
                    object p;
                    if (x.TryGetCurrentPattern(SelectionItemPattern.Pattern, out p)) ((SelectionItemPattern)p).Select();
                    else if (x.TryGetCurrentPattern(InvokePattern.Pattern, out p)) ((InvokePattern)p).Invoke();
                    else continue;
                    Va(f.H); return;
                }
            }
        }
        throw new Exception("aucun onglet à ce nom");
    }
    static string Plat(string s) { return new string(s.ToLowerInvariant().Normalize(NormalizationForm.FormD).Where(c => System.Globalization.CharUnicodeInfo.GetUnicodeCategory(c) != System.Globalization.UnicodeCategory.NonSpacingMark).ToArray()); }

    // Texte complet du document, y compris ce qui n'est pas encore defile.
    static void Page()
    {
        object p; string s = "";
        foreach (AutomationElement d in AutomationElement.FromHandle(fenetre).FindAll(TreeScope.Descendants, new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Document)))
        {
            if (d.Current.IsPassword || !d.TryGetCurrentPattern(TextPattern.Pattern, out p)) continue;
            string t = ((TextPattern)p).DocumentRange.GetText(20000); if (t.Length > s.Length) s = t;
        }
        if (s.Trim() == "") throw new Exception("pas de texte à lire dans cette fenêtre");
        o.WriteLine("T\t" + Convert.ToBase64String(Encoding.UTF8.GetBytes(s)));
    }

    static MONITORINFO Moniteur(IntPtr m) { var i = new MONITORINFO(); i.cb = Marshal.SizeOf(typeof(MONITORINFO)); GetMonitorInfo(m, ref i); return i; }

    // ecran1 : le principal. ecran2 : l'autre. ecran_gauche, ecran_droite : selon leur place. ecran_autre : celui ou la fenetre n'est pas.
    static void VersEcran(IntPtr h, string lequel)
    {
        var tous = new List<IntPtr>(); EnumDisplayMonitors(IntPtr.Zero, IntPtr.Zero, (m, dc, r, p) => { tous.Add(m); return true; }, IntPtr.Zero);
        if (tous.Count < 2) throw new Exception("il n'y a qu'un écran branché");
        var ici = MonitorFromWindow(h, 2); var rangs = tous.OrderBy(m => Moniteur(m).ecran.L).ToList(); var autres = rangs.Where(m => (Moniteur(m).f & 1) == 0).ToList();
        IntPtr but = lequel == "ecran1" ? tous.First(m => (Moniteur(m).f & 1) == 1) : lequel == "ecran2" ? autres[0] : lequel == "ecran_gauche" ? rangs.First()
            : lequel == "ecran_droite" ? rangs.Last() : lequel == "ecran_autre" ? rangs.First(m => m != ici) : IntPtr.Zero;
        if (but == IntPtr.Zero) throw new Exception("écran inconnu");
        bool pleine = IsZoomed(h); if (IsIconic(h) || pleine) ShowWindow(h, 9);
        if (but != MonitorFromWindow(h, 2))
        {
            RECT a = Moniteur(MonitorFromWindow(h, 2)).utile, b = Moniteur(but).utile, w; GetWindowRect(h, out w);
            double kx = (double)(b.R - b.L) / (a.R - a.L), ky = (double)(b.B - b.T) / (a.B - a.T);
            int l = Math.Min(b.R - b.L, (int)((w.R - w.L) * kx)), t = Math.Min(b.B - b.T, (int)((w.B - w.T) * ky));
            int x = Math.Max(b.L, Math.Min(b.R - l, b.L + (int)((w.L - a.L) * kx))), y = Math.Max(b.T, Math.Min(b.B - t, b.T + (int)((w.T - a.T) * ky)));
            // Deux fois : au premier passage, l'appli change sa taille parce que l'echelle de l'autre ecran est differente.
            for (int i = 0; i < 2; i++) { SetWindowPos(h, IntPtr.Zero, x, y, l, t, 0x0004); Thread.Sleep(60); }
            if (MonitorFromWindow(h, 2) != but) throw new Exception("cette fenêtre refuse de changer d'écran");
        }
        if (pleine) ShowWindow(h, 3);
        Avance(h);
    }

    static void Fenetre(int moi, string action, long laquelle)
    {
        var l = Toutes(moi); var f = laquelle == 0 ? Dessus(l, "") : l.FirstOrDefault(x => x.H.ToInt64() == laquelle);
        if (f == null) throw new Exception("aucune fenêtre à ce nom");
        var h = f.H;
        if (action == "reduire") ShowWindow(h, 6);
        else if (action == "agrandir") ShowWindow(h, 3);
        else if (action == "restaurer") ShowWindow(h, 9);
        else if (action == "fermer") PostMessage(h, 0x10, IntPtr.Zero, IntPtr.Zero);
        else if (action == "gauche" || action == "droite")
        {
            ShowWindow(h, 9); var m = new MONITORINFO(); m.cb = Marshal.SizeOf(typeof(MONITORINFO)); GetMonitorInfo(MonitorFromWindow(h, 2), ref m);
            int w = (m.utile.R - m.utile.L) / 2;
            // Les fenetres de Windows 11 ont 7 px de bord invisible.
            SetWindowPos(h, IntPtr.Zero, m.utile.L + (action == "droite" ? w : 0) - 7, m.utile.T, w + 14, m.utile.B - m.utile.T + 7, 0x0004);
        }
        else if (action.StartsWith("ecran")) VersEcran(h, action);
        else throw new Exception("action inconnue");
        o.WriteLine("OK\t" + Net(f.Proc, 60) + "\t" + Net(f.Titre, 80));
    }

    static void Ecris(AutomationElement x, string b64, bool remplace)
    {
        if (x.Current.IsPassword) throw new Exception("champ de mot de passe");
        Devant(); try { x.SetFocus(); } catch (InvalidOperationException) { }  // le clic a deja place le curseur
        Thread.Sleep(40);
        var f = AutomationElement.FocusedElement; if (f != null && f.Current.IsPassword) throw new Exception("champ de mot de passe");
        if (remplace) { Combo2("ctrl+a"); Thread.Sleep(20); }
        string avant = Valeur(x); Texte(b64); Thread.Sleep(80);
        // Certaines applis ignorent la frappe simulee : le texte sera colle a la place.
        o.WriteLine(avant != null && Valeur(x) == avant ? "OK\tvide" : "OK\tecrit");
    }
    static string Valeur(AutomationElement x)
    {
        object p; try { return x.TryGetCurrentPattern(ValuePattern.Pattern, out p) ? ((ValuePattern)p).Current.Value : null; } catch { return null; }
    }

    static void Combo(string c)
    {
        bool media = new[] { "lecture", "suivant", "precedent", "son_plus", "son_moins", "muet" }.Contains(c);
        if (!media) Devant();
        Combo2(c); o.WriteLine("OK\ttouche");
    }
    static void Combo2(string c)
    {
        var k = c.Split('+'); ushort vk; var l = new List<ushort>();
        foreach (var t in k) { if (!Touches.TryGetValue(t, out vk)) throw new Exception("touche non permise : " + t); l.Add(vk); }
        Envoie(l.Select(v => Cle(v, 0)).Concat(Enumerable.Reverse(l).Select(v => Cle(v, 2))).ToArray());
    }

    static void Defile(int sens, int crans)
    {
        Devant(); RECT r; GetWindowRect(fenetre, out r); POINT p; GetCursorPos(out p);
        // La molette agit sous la souris : on ne la deplace que si elle est hors de la fenetre.
        if (GetAncestor(WindowFromPoint(p), 2) != fenetre) SetCursorPos((r.L + r.R) / 2, (r.T + r.B) / 2);
        for (int i = 0; i < crans * 3; i++) { Envoie(Souris(0x800, sens * 40)); Thread.Sleep(i < 3 || i > crans * 3 - 5 ? 16 : 8); }
        o.WriteLine("OK\tdefile");
    }

    static INPUT Souris(uint f, int d) { var i = new INPUT { type = 0 }; i.u.mi.flags = f; i.u.mi.data = unchecked((uint)d); return i; }
    static INPUT Cle(ushort v, uint f) { var i = new INPUT { type = 1 }; i.u.ki.vk = v; i.u.ki.flags = f | (v >= 0x21 && v <= 0x28 || v >= 0xAD ? 1u : 0u); return i; }
    static INPUT Uni(char c, uint f) { var i = new INPUT { type = 1 }; i.u.ki.scan = c; i.u.ki.flags = f; return i; }
    static void Envoie(params INPUT[] i)
    {
        if (SendInput((uint)i.Length, i, Marshal.SizeOf(typeof(INPUT))) != i.Length) throw new Exception("Windows a bloqué la saisie (app lancée en administrateur ?)");
    }
}

// Volume general et volume par application (Core Audio).
static class Son
{
    [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class Enumerateur { }
    [Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IEnum { int a(); int Defaut(int flux, int role, out IAppareil d); }
    [Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAppareil { int Active(ref Guid i, int c, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
    [Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IVolume
    {
        int a(); int b(); int c(); int d(); int Mettre(float v, IntPtr g); int f(); int Lire(out float v); int h(); int i(); int j(); int k();
        int Muet([MarshalAs(UnmanagedType.Bool)] bool m, IntPtr g);
    }
    [Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IGestion { int a(); int b(); int Liste(out ISessions s); }
    [Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISessions { int Nombre(out int n); int Prendre(int i, [MarshalAs(UnmanagedType.IUnknown)] out object s); }
    [Guid("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISession2 { int a(); int b(); int c(); int d(); int e(); int f(); int g(); int h(); int i(); int j(); int k(); int Pid(out uint p); }
    [Guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISimple { int Mettre(float v, IntPtr g); int Lire(out float v); int Muet([MarshalAs(UnmanagedType.Bool)] bool m, IntPtr g); }

    static object Active(Type t)
    {
        IAppareil d; ((IEnum)new Enumerateur()).Defaut(0, 1, out d); var g = t.GUID; object r; d.Active(ref g, 23, IntPtr.Zero, out r); return r;
    }
    static float Cible(string v, float actuel)
    {
        float n = float.Parse(v, System.Globalization.CultureInfo.InvariantCulture) / 100;
        if (v[0] == '+' || v[0] == '-') n += actuel;
        return Math.Max(0, Math.Min(1, n));
    }
    // valeur : "30", "+10", "-10", "muet", "son" ou "" pour lire.
    public static string Regle(string app, string v)
    {
        float x = 0;
        if (app == "")
        {
            var g = (IVolume)Active(typeof(IVolume)); g.Lire(out x);
            if (v == "muet") g.Muet(true, IntPtr.Zero);
            else if (v == "son") g.Muet(false, IntPtr.Zero);
            else if (v != "") { x = Cible(v, x); g.Mettre(x, IntPtr.Zero); if (x > 0) g.Muet(false, IntPtr.Zero); }
            return ((int)Math.Round(x * 100)).ToString();
        }
        ISessions l; ((IGestion)Active(typeof(IGestion))).Liste(out l); int n, vus = 0; l.Nombre(out n);
        for (int i = 0; i < n; i++)
        {
            object s; l.Prendre(i, out s); uint pid; ((ISession2)s).Pid(out pid); string nom = "";
            try { var p = Process.GetProcessById((int)pid); nom = p.ProcessName + " " + p.MainWindowTitle; } catch { }
            if (nom.Replace(" ", "").Replace("-", "").IndexOf(app.Replace(" ", ""), StringComparison.OrdinalIgnoreCase) < 0) continue;
            vus++; var w = (ISimple)s; w.Lire(out x);
            if (v == "muet") w.Muet(true, IntPtr.Zero); else if (v == "son") w.Muet(false, IntPtr.Zero);
            else if (v != "") { x = Cible(v, x); w.Mettre(x, IntPtr.Zero); w.Muet(false, IntPtr.Zero); }
        }
        if (vus == 0) throw new Exception("« " + app + " » ne fait pas de son en ce moment");
        return ((int)Math.Round(x * 100)).ToString();
    }
}
