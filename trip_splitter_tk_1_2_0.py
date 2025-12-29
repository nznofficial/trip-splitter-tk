import tkinter as tk
from tkinter import ttk, messagebox
from decimal import Decimal, ROUND_HALF_UP, getcontext

getcontext().prec = 28

# ----------------------------
# Currency configuration
# ----------------------------
# Display-only: amounts are currency-agnostic, we just change the symbol shown in the UI.
CURRENCIES = {
    "Euro (€)": "€",
    "US Dollar ($)": "$",
    "British Pound (£)": "£",
}
DEFAULT_CURRENCY = "US Dollar ($)"



def money(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def settle(spends: dict[str, Decimal]):
    if len(spends) < 2:
        raise ValueError("Need at least 2 people.")

    total = sum(spends.values(), Decimal("0.00"))
    share = money(total / Decimal(len(spends)))

    balances = {n: money(spends[n] - share) for n in spends}
    creditors = [[n, balances[n]] for n in balances if balances[n] > 0]
    debtors = [[n, -balances[n]] for n in balances if balances[n] < 0]

    creditors.sort(key=lambda x: x[1], reverse=True)
    debtors.sort(key=lambda x: x[1], reverse=True)

    txns = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        amt = money(min(debtors[i][1], creditors[j][1]))
        txns.append((debtors[i][0], creditors[j][0], amt))
        debtors[i][1] -= amt
        creditors[j][1] -= amt
        if debtors[i][1] == 0:
            i += 1
        if creditors[j][1] == 0:
            j += 1

    return share, total, balances, txns


class TripSplitterApp(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=12)
        self.master = master
        self._build_ui()

    def _build_ui(self):
        self.master.title("Trip Expense Splitter")
        self.master.minsize(720, 520)

        input_frame = ttk.LabelFrame(self, text="Add a person")
        input_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        input_frame.columnconfigure(1, weight=1)

        ttk.Label(input_frame, text="Name").grid(row=0, column=0, padx=(10, 6), pady=10)
        self.name_var = tk.StringVar()
        ttk.Entry(input_frame, textvariable=self.name_var).grid(row=0, column=1, sticky="ew", padx=6)

        self.spent_label = ttk.Label(input_frame, text="Spent (€)")
        self.spent_label.grid(row=0, column=2, padx=(10, 6))
        self.amount_var = tk.StringVar()
        ttk.Entry(input_frame, textvariable=self.amount_var, width=14).grid(row=0, column=3, padx=6)

        ttk.Button(input_frame, text="Add", command=self.add_person).grid(row=0, column=4, padx=10)

        table_frame = ttk.LabelFrame(self, text="Participants")
        table_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(table_frame, columns=("name", "spent"), show="headings", height=10)
        self.tree.heading("name", text="Name")
        self.tree.heading("spent", text="Spent (€)")  # updated by apply_currency()
        self.tree.column("name", width=350, anchor="w")
        self.tree.column("spent", width=140, anchor="e")
        self.tree.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        scrollbar.grid(row=0, column=1, sticky="ns", pady=10)

        ttk.Button(table_frame, text="Remove Selected", command=self.remove_selected).grid(row=1, column=0, sticky="w", padx=10)

        bottom = ttk.Frame(self)
        bottom.grid(row=2, column=0, sticky="ew")
        bottom.columnconfigure(4, weight=1)

        # Currency dropdown
        ttk.Label(bottom, text="Currency").grid(row=0, column=0, sticky="w")
        self.currency_name_var = tk.StringVar(value=DEFAULT_CURRENCY)
        self.currency_combo = ttk.Combobox(
            bottom,
            textvariable=self.currency_name_var,
            values=list(CURRENCIES.keys()),
            state="readonly",
            width=16,
        )
        self.currency_combo.grid(row=0, column=1, padx=(6, 12), sticky="w")
        self.currency_combo.bind("<<ComboboxSelected>>", lambda e: self.apply_currency())

        ttk.Button(bottom, text="Calculate Settlement", command=self.calculate).grid(row=0, column=2, padx=(0, 12))

        ttk.Button(bottom, text="Restart", command=self.restart).grid(row=0, column=3, padx=(0, 12))

        self.summary_var = tk.StringVar(value="Add at least two people, then calculate.")
        ttk.Label(bottom, textvariable=self.summary_var).grid(row=0, column=4, sticky="w")

        results_frame = ttk.LabelFrame(self, text="Who pays who")
        results_frame.grid(row=3, column=0, sticky="nsew")
        self.rowconfigure(3, weight=1)

        self.results = tk.Text(results_frame, height=10, wrap="word")
        self.results.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

        self.apply_currency()

        self.grid(sticky="nsew")

    def currency_symbol(self) -> str:
        return CURRENCIES.get(self.currency_name_var.get(), "€")

    def apply_currency(self):
        sym = self.currency_symbol()

        # Update labels/headers
        if hasattr(self, "spent_label"):
            self.spent_label.configure(text=f"Spent ({sym})")
        if hasattr(self, "tree"):
            self.tree.heading("spent", text=f"Spent ({sym})")

        # Refresh results (if any) to reflect the new symbol
        if hasattr(self, "results") and self.results.get("1.0", "end").strip():
            try:
                self.calculate()
            except Exception:
                pass

    def add_person(self):
        name = self.name_var.get().strip()
        raw_amount = self.amount_var.get().strip()

        if not name or not raw_amount:
            messagebox.showerror("Error", "Enter name and amount")
            return

        try:
            amount = money(Decimal(raw_amount))
            if amount < 0:
                raise ValueError
        except Exception:
            messagebox.showerror("Error", "Invalid amount")
            return

        for item in self.tree.get_children():
            if self.tree.set(item, "name") == name:
                messagebox.showerror("Error", "Duplicate name")
                return

        self.tree.insert("", "end", values=(name, f"{amount:.2f}"))
        self.name_var.set("")
        self.amount_var.set("")

    def remove_selected(self):
        for item in self.tree.selection():
            self.tree.delete(item)

    def restart(self):
        """Clear all entered data and reset the UI to its initial state."""
        # Clear participants
        for item in self.tree.get_children():
            self.tree.delete(item)

        # Clear inputs
        self.name_var.set("")
        self.amount_var.set("")

        # Clear results
        self.results.delete("1.0", "end")

        # Reset currency
        self.currency_name_var.set(DEFAULT_CURRENCY)
        self.apply_currency()

        # Reset summary
        self.summary_var.set("Add at least two people, then calculate.")

    def calculate(self):
        spends = {self.tree.set(i, "name"): money(Decimal(self.tree.set(i, "spent")))
                  for i in self.tree.get_children()}

        if len(spends) < 2:
            messagebox.showerror("Error", "Need at least 2 people")
            return

        share, total, balances, txns = settle(spends)

        sym = self.currency_symbol()
        self.summary_var.set(f"Total {sym}{total:.2f} | Share {sym}{share:.2f}")
        self.results.delete("1.0", "end")

        self.results.insert("end", "Settlement:\n")
        if not txns:
            self.results.insert("end", "Everyone is even\n")
        else:
            for payer, receiver, amt in txns:
                self.results.insert("end", f"{payer} → {receiver}: {sym}{amt:.2f}")


if __name__ == "__main__":
    root = tk.Tk()
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)
    TripSplitterApp(root)
    root.mainloop()
