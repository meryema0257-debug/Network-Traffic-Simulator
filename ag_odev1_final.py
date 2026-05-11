import tkinter as tk
from tkinter import ttk, messagebox
import math
import random
import collections

# Matplotlib Denetçi Ajan Kontrolü
try:
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    MATPLOTLIB_AVAILABLE = True
except Exception:
    MATPLOTLIB_AVAILABLE = False

class AgSimulasyonuApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Ağ Trafiği ve Gecikme Simülatörü")
        self.root.geometry("1100x750") # Geniş ve ferah bir ekran
        
        # --- Sol Panel: Parametre Girişleri ---
        left_frame = ttk.LabelFrame(root, text="Parametreler", padding=15)
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)

        # Giriş alanlarını manuel ve güvenli isimlendirmeyle oluşturalım
        self.n_input = self.create_field(left_frame, "Veri miktarı n (bit):", "8000")
        self.r_input = self.create_field(left_frame, "Veri iletim hızı R (bps):", "800000")
        self.d_input = self.create_field(left_frame, "Mesafe d (metre):", "1000")
        self.v_input = self.create_field(left_frame, "Yayılım hızı v (m/sn):", "200000000")
        self.lam_input = self.create_field(left_frame, "Poisson: saniyede paket (λ):", "2.5")
        self.bit_input = self.create_field(left_frame, "Hat kodlaması - bit dizisi:", "10110")

        self.btn_simulate = ttk.Button(left_frame, text="SİMÜLE ET", command=self.run_simulation)
        self.btn_simulate.pack(pady=25, fill=tk.X)

        # --- Sağ Panel: Sekmeler ---
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(side=tk.RIGHT, expand=True, fill=tk.BOTH, padx=10, pady=10)

        # Sekme 1: Analiz Raporu
        self.tab_report = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_report, text="Analiz Raporu")
        self.report_text = tk.Text(self.tab_report, wrap=tk.WORD, font=("Consolas", 10))
        self.report_text.pack(expand=True, fill=tk.BOTH, padx=5, pady=5)

        # Sekme 2: Grafik Analizi
        self.tab_graph = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_graph, text="Poisson Grafik Analizi")
        self.graph_container = ttk.Frame(self.tab_graph)
        self.graph_container.pack(expand=True, fill=tk.BOTH)

    def create_field(self, parent, label_text, default_val):
        label = ttk.Label(parent, text=label_text)
        label.pack(anchor=tk.W, pady=(5, 0))
        entry = ttk.Entry(parent)
        entry.insert(0, default_val)
        entry.pack(fill=tk.X, pady=(0, 5))
        return entry

    def run_simulation(self):
        try:
            # Girişleri güvenli bir şekilde alalım
            n = float(self.n_input.get())
            r = float(self.r_input.get())
            d = float(self.d_input.get())
            v = float(self.v_input.get())
            lam = float(self.lam_input.get())
            bit_string = self.bit_input.get()

            # 1. Gecikme Hesaplamaları
            t_trans = n / r
            t_prop = d / v
            t_total = t_trans + t_prop

            # 2. Poisson Trafiği Oluşturma
            num_slots = 500
            # Poisson Örnekleme (Knuth Algoritması)
            packets = []
            for _ in range(num_slots):
                L = math.exp(-lam)
                k, p = 0, 1.0
                while p > L:
                    k += 1
                    p *= random.random()
                packets.append(k - 1)

            avg_p = sum(packets) / num_slots
            var_p = sum((x - avg_p)**2 for x in packets) / num_slots
            dispersion = var_p / avg_p if avg_p > 0 else 0

            # 3. Rapor Yazımı
            report = f"=== FİZİKSEL KATMAN ANALİZİ ===\n"
            report += f"İletim Gecikmesi (n/R): {t_trans:.6f} saniye\n"
            report += f"Yayılım Gecikmesi (d/v): {t_prop:.6f} saniye\n"
            report += f"TOPLAM GECİKME: {t_total:.6f} saniye\n\n"
            
            report += f"=== POISSON TRAFİK DENETİMİ ===\n"
            report += f"Gözlemlenen Ortalama: {avg_p:.2f}\n"
            report += f"Gözlemlenen Varyans: {var_p:.2f}\n"
            report += f"Dağılım İndeksi (V/O): {dispersion:.4f}\n"
            report += f"Durum: {'Poisson Dağılımına Uygun' if 0.8 < dispersion < 1.2 else 'Poisson Dışı Trafik'}\n\n"
            
            report += f"=== HAT KODLAMASI (ASCII) ===\n"
            report += self.generate_ascii_line_coding(bit_string)

            self.report_text.delete("1.0", tk.END)
            self.report_text.insert(tk.END, report)

            # 4. Grafik Çizimi
            self.update_graph(packets, lam)

        except ValueError:
            messagebox.showerror("Hata", "Lütfen tüm alanlara geçerli sayısal değerler girin!")

    def generate_ascii_line_coding(self, bits):
        nrz = "NRZ-L:     "
        manchester = "Manchester:"
        for b in bits:
            if b == '1':
                nrz += " ‾|_"
                manchester += " _|‾"
            else:
                nrz += " _|‾"
                manchester += " ‾|_"
        return nrz + "\n" + manchester

    def update_graph(self, data, lam):
        # Önce eski grafiği temizleyelim
        for widget in self.graph_container.winfo_children():
            widget.destroy()

        if not MATPLOTLIB_AVAILABLE:
            ttk.Label(self.graph_container, text="Matplotlib yüklü değil, grafik gösterilemiyor.").pack(pady=20)
            return

        try:
            fig, ax = plt.subplots(figsize=(6, 4))
            counts = collections.Counter(data)
            x_vals = sorted(counts.keys())
            y_vals = [counts[x] / len(data) for x in x_vals]

            # Simülasyon Verisi (Barlar)
            ax.bar(x_vals, y_vals, color='skyblue', alpha=0.7, label='Simülasyon')
            
            # Teorik Poisson Eğrisi
            tx = list(range(max(x_vals) + 1))
            ty = [(math.exp(-lam) * (lam**k)) / math.factorial(k) for k in tx]
            ax.plot(tx, ty, 'r-o', linewidth=2, label='Teorik Poisson')

            ax.set_title(f"Poisson Dağılım Doğrulaması (λ={lam})")
            ax.set_xlabel("Saniyedeki Paket Sayısı")
            ax.set_ylabel("Görülme Olasılığı")
            ax.legend()

            canvas = FigureCanvasTkAgg(fig, master=self.graph_container)
            canvas.draw()
            canvas.get_tk_widget().pack(expand=True, fill=tk.BOTH)
        except Exception as e:
            ttk.Label(self.graph_container, text=f"Grafik hatası: {e}").pack()

if __name__ == "__main__":
    root = tk.Tk()
    app = AgSimulasyonuApp(root)
    root.mainloop()