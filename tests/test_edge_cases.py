"""Regression tests for error handling, graph interactions and Qt entry point."""
import json
import runpy
import sys

import pytest
from PyQt5 import QtCore, QtGui, QtWidgets

from studio import gui
from studio.domain import Node, Project, StudioError
from studio.quality import Contract, read_records


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    messages = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning",
                        lambda parent, title, message: messages.append(message))
    monkeypatch.setattr(QtWidgets.QMessageBox, "question",
                        lambda *args: QtWidgets.QMessageBox.Yes)
    win = gui.StudioWindow(history_path=tmp_path / "history.sqlite",
                           demo_root=tmp_path / "demo")
    qtbot.addWidget(win)
    win.show()
    yield win, messages
    win.dirty = False


def test_invalid_domain_and_raw_contract_and_json(tmp_path):
    with pytest.raises(StudioError, match="Nó inválido"):
        Project().add_node("not-a-node")
    with pytest.raises(StudioError, match="Estrutura de contrato"):
        Contract.from_dict({"name": "incompleto"})
    source = tmp_path / "overflow.json"
    source.write_text('[{"value":1e999}]', encoding="utf-8")
    with pytest.raises(StudioError, match="não finito"):
        read_records(source)


def test_graph_selection_zoom_and_release(window, qtbot):
    win, _ = window
    win.load_demo()
    graph = win.graph
    node = graph.items_by_id["b_cursos"]
    with qtbot.waitSignal(graph.selected, timeout=1000) as event:
        node.setSelected(True)
    assert event.args == ["b_cursos"]
    assert win.archNode.currentText() == "b_cursos"
    scale = graph.transform().m11()
    pos = QtCore.QPointF(graph.viewport().rect().center())
    global_pos = QtCore.QPointF(graph.viewport().mapToGlobal(pos.toPoint()))
    for delta in (120, -120):
        wheel = QtGui.QWheelEvent(pos, global_pos, QtCore.QPoint(),
                                 QtCore.QPoint(0, delta), QtCore.Qt.NoButton,
                                 QtCore.Qt.NoModifier, QtCore.Qt.NoScrollPhase, False)
        graph.wheelEvent(wheel)
        assert wheel.isAccepted()
        if delta > 0:
            assert graph.transform().m11() > scale
    assert graph.transform().m11() == pytest.approx(scale)
    qtbot.mouseRelease(graph.viewport(), QtCore.Qt.LeftButton, pos=pos.toPoint())
    assert graph.sceneRect().contains(graph.scene_obj.itemsBoundingRect())


def test_bad_open_save_and_demo(window, tmp_path, monkeypatch):
    win, messages = window
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName",
                        lambda *args: (str(bad), ""))
    win.open_project()
    assert messages and not win.project.nodes
    folder = tmp_path / "folder"
    folder.mkdir()
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName",
                        lambda *args: (str(folder), ""))
    win.dirty = True
    win.save_project()
    assert folder.is_dir() and win.dirty
    assert len(messages) == 2
    def fail(*args):
        raise OSError("demo indisponível")
    monkeypatch.setattr(gui, "generate", fail)
    win.load_demo()
    assert messages[-1] == "demo indisponível"


def test_invalid_gui_edits(window, monkeypatch):
    win, messages = window
    win.edit_node()
    assert "Nó não encontrado" in messages[-1]
    win.simulate()
    assert "Nó não encontrado" in messages[-1]
    def invalid_new(dialog):
        dialog.id.setText("invalid-id")
        dialog.label.setText("Rótulo")
        return QtWidgets.QDialog.Accepted
    monkeypatch.setattr(gui.NodeDialog, "exec_", invalid_new)
    win.add_node()
    assert not win.project.nodes and "ID deve" in messages[-1]
    win.load_demo()
    before = win.project.node("b_matriculas").label
    win.archNode.setCurrentText("b_matriculas")
    def invalid_edit(dialog):
        dialog.label.setText("")
        return QtWidgets.QDialog.Accepted
    monkeypatch.setattr(gui.NodeDialog, "exec_", invalid_edit)
    win.edit_node()
    assert win.project.node("b_matriculas").label == before
    assert "Informe um nome" in messages[-1]
    win.edgeFrom.setCurrentText("b_matriculas")
    win.edgeTo.setCurrentText("b_cursos")
    win.remove_edge()
    assert len(win.project.edges) == 14
    assert messages[-1]


def test_validation_without_references_and_failed_exports(window, tmp_path, monkeypatch):
    win, messages = window
    win.load_demo()
    win.reference_file = None
    win.run_validation()
    assert win.last_result.summary["status"] == "BLOQUEADO"
    assert "REFERENCE_MISSING" in win.last_result.summary["por_regra"]
    assert win.historyTable.rowCount() == 1
    def fail(*args):
        raise OSError("destino indisponível")
    monkeypatch.setattr(gui, "export_result", fail)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getExistingDirectory",
                        lambda *args: str(tmp_path))
    win.export()
    assert messages[-1] == "destino indisponível"
    win.iNode.setCurrentText("b_matriculas")
    win.simulate()
    monkeypatch.setattr(gui, "atomic_json", fail)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName",
                        lambda *args: (str(tmp_path / "impacto.json"), ""))
    win.export_impact()
    assert messages[-1] == "destino indisponível"
    assert not (tmp_path / "impacto.json").exists()


def test_entry_point_invalid_smoke_arguments():
    with pytest.raises(SystemExit) as exc:
        gui.main(["--smoke-test"])
    assert exc.value.code == 2


@pytest.mark.parametrize("force_error", [False, True])
def test_qt_module_entry_point(qapp, tmp_path, monkeypatch, capsys, force_error):
    # Use the pytest-qt QApplication rather than constructing a second instance.
    # The actual module, timer, event loop and demo are exercised.
    class QtWidgetsProxy:
        def __getattr__(self, name):
            return (lambda argv: qapp) if name == "QApplication" else getattr(QtWidgets, name)
    monkeypatch.setattr(gui, "QtWidgets", QtWidgetsProxy())
    args = ["studio", "--demo", "--smoke-test",
            "--history", str(tmp_path / "history.sqlite"),
            "--demo-root", str(tmp_path / "demo")]
    monkeypatch.setattr(sys, "argv", args)
    if force_error:
        def failing_validation(win):
            win.error("falha sintética controlada")
        monkeypatch.setattr(gui.StudioWindow, "run_validation", failing_validation)
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("studio", run_name="__main__")
    output = capsys.readouterr()
    if force_error:
        assert exc.value.code == 1
        assert "falha sintética controlada" in output.err
    else:
        assert exc.value.code == 0
        assert "Smoke Qt:" in output.out
        assert (tmp_path / "history.sqlite").exists()


def test_reader_extension_contract_and_finite_decimal(tmp_path):
    from studio.quality import Reader

    class UnsupportedReader(Reader):
        def read(self, path):
            return super().read(path)

    # The base protocol does not silently implement an unsupported format.
    with pytest.raises(NotImplementedError):
        UnsupportedReader().read(tmp_path / "unsupported")

    source = tmp_path / "decimal.json"
    source.write_text('[{"value":1.25}]', encoding="utf-8")
    columns, rows = read_records(source)
    assert columns == ["value"]
    assert rows == [{"value": 1.25}]
