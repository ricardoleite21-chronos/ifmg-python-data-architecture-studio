import json
from pathlib import Path
import pytest
from PyQt5 import QtWidgets,QtCore
from studio.gui import StudioWindow,NodeDialog
from studio.domain import Node,Project

@pytest.fixture
def win(qtbot,tmp_path,monkeypatch):
    monkeypatch.setattr(QtWidgets.QMessageBox,"question",lambda *a:QtWidgets.QMessageBox.Yes)
    w=StudioWindow(history_path=tmp_path/"history.sqlite",demo_root=tmp_path/"demo")
    qtbot.addWidget(w)
    w.show();qtbot.waitExposed(w)
    yield w
    w.dirty=False

def click(qtbot,w,label):
    btn=next(b for b in w.findChildren(QtWidgets.QPushButton) if b.text()==label)
    qtbot.mouseClick(btn,QtCore.Qt.LeftButton)

def test_load_demo_via_button(win,qtbot):
    click(qtbot,win,"Carregar demonstração")
    assert len(win.project.nodes)==12 and len(win.graph.items_by_id)==12
    assert win.current_file.name=="matriculas.csv"

def test_validate_gui_and_filters(win,qtbot):
    click(qtbot,win,"Carregar demonstração");win.tabs.setCurrentIndex(1)
    click(qtbot,win,"Validar lote")
    assert win.exportButton.isEnabled() and win.issueTable.rowCount()==11
    assert win.recordsTable.rowCount()==11
    win.issueFilter.setText("REFERENCE");assert win.issueTable.rowCount()==2
    win.recordMode.setCurrentText("Aprovados");assert win.recordsTable.rowCount()==109
    assert win.historyTable.rowCount()==1 and win.last_impact["total"]==5
    assert "90.83%" in win.qualitySummary.text()

def test_impact_click_highlights(win,qtbot):
    click(qtbot,win,"Carregar demonstração")
    win.archNode.setCurrentText("b_matriculas");click(qtbot,win,"Simular impacto")
    assert win.tabs.currentIndex()==2
    assert win.impactTable.rowCount()==5 and win.impactData["gold"]==2
    assert len(win.impactGraph.highlight)==5

def test_drag_position_and_edits(win,qtbot):
    click(qtbot,win,"Carregar demonstração")
    node=win.graph.items_by_id["b_cursos"];node.setPos(64,350)
    assert win.project.node("b_cursos").x==64 and win.dirty
    assert len(win.graph.edge_items)==28
    win.edgeFrom.setCurrentText("s_cursos");win.edgeTo.setCurrentText("g_permanencia")
    click(qtbot,win,"Conectar");assert len(win.project.edges)==15
    click(qtbot,win,"Remover conexão");assert len(win.project.edges)==14

def test_reject_cycle_gui(win,qtbot,monkeypatch):
    click(qtbot,win,"Carregar demonstração")
    errs=[];monkeypatch.setattr(win,"error",lambda e:errs.append(str(e)))
    win.edgeFrom.setCurrentText("b_matriculas");win.edgeTo.setCurrentText("b_matriculas")
    click(qtbot,win,"Conectar"); assert "circular" in errs[0] and len(win.project.edges)==14

def test_apply_contract(win,qtbot):
    click(qtbot,win,"Carregar demonstração");win.tabs.setCurrentIndex(1)
    win.qNode.setCurrentText("s_cursos")
    click(qtbot,win,"Aplicar contrato ao recurso")
    assert "s_cursos" in win.project.contracts

def test_invalid_contract_gui(win,qtbot,monkeypatch):
    click(qtbot,win,"Carregar demonstração");win.tabs.setCurrentIndex(1)
    errs=[];monkeypatch.setattr(win,"error",lambda e:errs.append(str(e)))
    win.contractEdit.setPlainText("{") 
    click(qtbot,win,"Aplicar contrato ao recurso");assert errs

def test_save_open_and_delete(win,qtbot,tmp_path,monkeypatch):
    win.load_demo();path=tmp_path/"save.json"
    monkeypatch.setattr(QtWidgets.QFileDialog,"getSaveFileName",lambda *a:(str(path),""))
    click(qtbot,win,"Salvar projeto");assert path.exists()
    win.archNode.setCurrentText("b_matriculas")
    monkeypatch.setattr(QtWidgets.QMessageBox,"question",lambda *a:QtWidgets.QMessageBox.Yes)
    click(qtbot,win,"Excluir");assert len(win.project.nodes)==11
    monkeypatch.setattr(QtWidgets.QFileDialog,"getOpenFileName",lambda *a:(str(path),""))
    click(qtbot,win,"Abrir JSON");assert len(win.project.nodes)==12

def test_export_buttons(win,qtbot,tmp_path,monkeypatch):
    win.load_demo();win.tabs.setCurrentIndex(1);win.run_validation()
    monkeypatch.setattr(QtWidgets.QFileDialog,"getExistingDirectory",lambda *a:str(tmp_path))
    click(qtbot,win,"Exportar resultado");out=next(tmp_path.glob("validacao_*"))
    assert json.loads((out/"resumo.json").read_text())["aprovados"]==109
    win.iNode.setCurrentText("b_matriculas");win.simulate();win.tabs.setCurrentIndex(2)
    output=tmp_path/"impact.json"
    monkeypatch.setattr(QtWidgets.QFileDialog,"getSaveFileName",lambda *a:(str(output),""))
    click(qtbot,win,"Exportar impacto");assert json.loads(output.read_text())["total"]==5

def test_new_project(win,qtbot,monkeypatch):
    monkeypatch.setattr(QtWidgets.QInputDialog,"getText",lambda *a:("Novo","yes"))
    click(qtbot,win,"Novo projeto");assert win.project.name=="Novo" and len(win.project.nodes)==0

def test_node_dialog(win,qtbot):
    d=NodeDialog(win);qtbot.addWidget(d);assert not d.id.isReadOnly()
    n=Node("a","A","Silver");d2=NodeDialog(win,n);qtbot.addWidget(d2)
    assert d2.id.isReadOnly() and d2.stage.currentText()=="Silver"

def test_quality_impact_integration(win,qtbot):
    win.load_demo();win.tabs.setCurrentIndex(1);win.run_validation()
    click(qtbot,win,"Visualizar impacto")
    assert win.tabs.currentIndex()==2 and win.impactData["total"]==5
    assert win.impactData["cenario"]=="Falha de processamento"
    win.tabs.setCurrentIndex(1); win.current_file=win.demo_root/"data"/"matriculas_drift.json";win.run_validation()
    click(qtbot,win,"Visualizar impacto")
    assert win.impactData["cenario"]=="Mudança incompatível de esquema"
    assert "versionar" in win.impactData["recomendacao"]

def test_choose_files_and_missing_source(win,qtbot,tmp_path,monkeypatch):
    win.load_demo();win.tabs.setCurrentIndex(1);file=win.demo_root/"data"/"matriculas.txt"
    monkeypatch.setattr(QtWidgets.QFileDialog,"getOpenFileName",lambda *a:(str(file),""))
    click(qtbot,win,"Escolher CSV / JSON / TXT");assert win.current_file==file
    ref=win.demo_root/"data"/"referencias.json"
    monkeypatch.setattr(QtWidgets.QFileDialog,"getOpenFileName",lambda *a:(str(ref),""))
    click(qtbot,win,"Referências JSON");assert win.reference_file==ref
    win.current_file=None;errs=[];monkeypatch.setattr(win,"error",lambda e:errs.append(str(e)))
    win.run_validation();assert errs and not win.exportButton.isEnabled()

def test_add_edit_node_via_buttons(win,qtbot,monkeypatch):
    def fake_exec(d):
        d.id.setText("new_table");d.label.setText("Nova tabela")
        d.stage.setCurrentText("Silver");d.critical.setCurrentText("Alta")
        return QtWidgets.QDialog.Accepted
    monkeypatch.setattr(NodeDialog,"exec_",fake_exec)
    click(qtbot,win,"Adicionar")
    assert win.project.node("new_table").label=="Nova tabela"
    def edit_exec(d):
        d.label.setText("Tabela editada");d.critical.setCurrentText("Crítica")
        return QtWidgets.QDialog.Accepted
    monkeypatch.setattr(NodeDialog,"exec_",edit_exec)
    click(qtbot,win,"Editar")
    assert win.project.node("new_table").criticality=="Crítica"
    assert win.project.node("new_table").label=="Tabela editada"

def test_project_decline_discard(win,qtbot,monkeypatch):
    win.load_demo();win.dirty=True
    monkeypatch.setattr(QtWidgets.QMessageBox,"question",lambda *a:QtWidgets.QMessageBox.No)
    assert not win.confirm_discard()
    click(qtbot,win,"Carregar demonstração")
    assert win.dirty
