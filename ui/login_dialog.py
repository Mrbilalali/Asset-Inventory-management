from tkinter import ttk, messagebox, simpledialog

from services.auth_service import AuthService

class LoginDialog(simpledialog.Dialog):
    def __init__(self, master, auth: AuthService):
        self.auth = auth
        self.user = None
        super().__init__(master, title="TCPL Inventory Login")

    def body(self, master):
        self.configure(bg="#f0f0f0")
        master.configure(bg="#f0f0f0")
        ttk.Label(master, text="Username", font=("Segoe UI", 10)).grid(row=0, column=0, padx=10, pady=10, sticky="e")
        ttk.Label(master, text="Password", font=("Segoe UI", 10)).grid(row=1, column=0, padx=10, pady=10, sticky="e")
        self.ent_user = ttk.Entry(master, width=30)
        self.ent_pass = ttk.Entry(master, width=30, show="*")
        self.ent_user.grid(row=0, column=1, padx=10, pady=10)
        self.ent_pass.grid(row=1, column=1, padx=10, pady=10)
        self.ent_user.focus()
        master.bind("<Return>", lambda e: self.ok())
        master.bind("<Escape>", lambda e: self.cancel())
        return self.ent_user

    def validate(self):
        u = self.ent_user.get().strip()
        p = self.ent_pass.get().strip()
        if not u or not p:
            messagebox.showerror("Error", "Enter username and password", parent=self)
            return False
        user, err = self.auth.login(u, p)
        if err:
            messagebox.showerror("Login failed", err, parent=self)
            return False
        self.user = user
        return True

    def apply(self):
        pass