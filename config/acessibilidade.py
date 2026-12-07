class FormAcessivelMixin:
    """Liga cada campo às mensagens de ajuda/erro (aria-describedby) e marca
    campos inválidos com aria-invalid, para leitores de tela (RNF04).
    Funciona também com prefixos (formulários de pessoas e formsets)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nome, campo in self.fields.items():
            id_campo = self.auto_id % self.add_prefix(nome)
            campo.widget.attrs["aria-describedby"] = f"{id_campo}-ajuda {id_campo}-erro"
            # Troca o "---------" padrão do Django por um texto compreensível.
            escolhas = list(getattr(campo, "choices", []) or [])
            if escolhas and escolhas[0] == ("", "---------"):
                campo.choices = [("", "Selecione" if campo.required else "Não informado")] + escolhas[1:]

    def full_clean(self):
        super().full_clean()
        for nome in self.errors:
            if nome in self.fields:
                self.fields[nome].widget.attrs["aria-invalid"] = "true"
