from types import SimpleNamespace

from services import database


class FakeRPC:
    def __init__(self, data):
        self.data = data

    def execute(self):
        return SimpleNamespace(data=self.data)


class FakeSupabase:
    def __init__(self, data):
        self.data = data
        self.calls = []

    def rpc(self, function_name, params):
        self.calls.append((function_name, params))
        return FakeRPC(self.data)


def test_restore_backup_delegates_atomic_batch_to_repository(monkeypatch):
    fake = FakeSupabase(2)
    monkeypatch.setattr(database, "supabase", fake)
    registros = [
        {
            "ano": 2025,
            "mes": "OUTUBRO",
            "descricao": "Conta",
            "valor": 80.0,
            "tipo": "Despesa",
            "status": "Pago",
        },
        {
            "ano": 2025,
            "mes": "NOVEMBRO",
            "descricao": "Mercado",
            "valor": 120.0,
            "tipo": "Despesa",
            "status": "Pendente",
        },
    ]

    resultado = database.restaurar_backup_transacoes(registros)

    assert resultado == 2
    assert fake.calls == [
        (
            "restaurar_backup_transacoes",
            {"p_registros": registros},
        )
    ]
