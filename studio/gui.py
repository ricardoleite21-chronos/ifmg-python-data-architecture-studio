"""Interface Qt: edição visual, contratos, validação, impacto e auditoria."""
from __future__ import annotations
from pathlib import Path
import json, math, tempfile
from dataclasses import asdict
from PyQt5 import QtCore, QtGui, QtWidgets, uic
from .domain import Project,Node,STAGES,CRITICALITIES,StudioError,impact_summary,atomic_json
from .quality import Contract,Validator,read_records
from .storage import History,export_result
from .demo import generate

COLORS={"Bronze":"#c47a42","Silver":"#8ba8c3","Gold":"#e5bd51","Consumo":"#65d5bc"}
STYLE="""
QMainWindow, QWidget {background:#101827;color:#e8effb;font-family:'DejaVu Sans';font-size:12px;}
QLabel#titleLabel {font-size:27px;font-weight:700;color:#f6faff;}
QLabel#eyebrow, QLabel#localBadge {font-size:10px;font-weight:700;color:#64d7be;letter-spacing:1px;}
QLabel#projectLabel {font-size:13px;color:#a8b8ce;}
QPushButton {background:#26364e;border:1px solid #40536d;border-radius:6px;padding:7px 11px;}
QPushButton:hover {background:#354e68;}
QPushButton:disabled {color:#687a90;background:#172234;}
QPushButton[primary="true"] {background:#087e79;border-color:#17aa9a;color:white;font-weight:bold;}
QTabWidget::pane {border:1px solid #30415a;border-radius:6px;background:#152033;}
QTabBar::tab {background:#1a283d;padding:10px 18px;color:#a8b8ce;border-top-left-radius:5px;border-top-right-radius:5px;}
QTabBar::tab:selected {background:#087e79;color:white;}
QLineEdit,QComboBox,QPlainTextEdit,QTableWidget {background:#172335;border:1px solid #384c68;border-radius:4px;padding:5px;}
QComboBox::drop-down {border:0;width:18px;}
QTableWidget {gridline-color:#2d4058;alternate-background-color:#1b2a40;}
QHeaderView::section {background:#273b55;color:#e8effb;padding:5px;border:0;}
QGroupBox {border:1px solid #354968;border-radius:6px;margin-top:10px;padding:8px;}
QGroupBox::title {subcontrol-origin:margin;left:10px;color:#a9c2e2;}
QGraphicsView {border:1px solid #354968;border-radius:6px;background:#131e30;}
QStatusBar {color:#a8b8ce;}
"""

def button(text,callback,primary=False):
    b=QtWidgets.QPushButton(text)
    b.setProperty("primary",primary)
    b.clicked.connect(callback)
    return b

def row(*widgets):
    layout=QtWidgets.QHBoxLayout()
    for w in widgets: layout.addWidget(w)
    layout.addStretch()
    return layout

def table(headers):
    t=QtWidgets.QTableWidget(0,len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setAlternatingRowColors(True)
    t.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
    t.horizontalHeader().setStretchLastSection(True)
    t.verticalHeader().hide()
    return t

def fill_table(t,rows):
    t.setRowCount(len(rows))
    for i,r in enumerate(rows):
        for j,v in enumerate(r):
            t.setItem(i,j,QtWidgets.QTableWidgetItem("" if v is None else str(v)))
    t.resizeColumnsToContents()

class DiagramNode(QtWidgets.QGraphicsRectItem):
    W,H=192,76
    def __init__(self,node,view):
        super().__init__(0,0,self.W,self.H)
        self.node=node;self.view=view
        self.setPos(node.x,node.y)
        self.setFlag(self.ItemIsSelectable)
        self.setFlag(self.ItemIsMovable)
        self.setFlag(self.ItemSendsGeometryChanges)
        self.setZValue(3)
        self.setBrush(QtGui.QColor("#20314a"))
        self.setPen(QtGui.QPen(QtGui.QColor(COLORS[node.stage]),2))
        title=QtWidgets.QGraphicsTextItem(node.label,self)
        title.setDefaultTextColor(QtGui.QColor("#f5f8fe"))
        title.setFont(QtGui.QFont("DejaVu Sans",10,QtGui.QFont.DemiBold))
        title.setTextWidth(self.W-10); title.setPos(7,4)
        sub=QtWidgets.QGraphicsSimpleTextItem(node.stage+"  ·  "+node.criticality,self)
        sub.setBrush(QtGui.QColor(COLORS[node.stage]))
        sub.setPos(10,51)

    def itemChange(self,change,value):
        if change==self.ItemPositionHasChanged and hasattr(self,"view") and self.scene() is not None:
            self.node.x=float(value.x()); self.node.y=float(value.y())
            self.view.update_edges()
            self.view.changed.emit()
        return super().itemChange(change,value)

class GraphView(QtWidgets.QGraphicsView):
    changed=QtCore.pyqtSignal()
    selected=QtCore.pyqtSignal(str)
    def __init__(self):
        super().__init__()
        self.setRenderHint(QtGui.QPainter.Antialiasing)
        self.setDragMode(self.RubberBandDrag)
        self.scene_obj=QtWidgets.QGraphicsScene(self)
        self.setScene(self.scene_obj)
        self.scene_obj.selectionChanged.connect(self._selected)
        self.items_by_id={}; self.edge_items=[]; self.project=Project()
        self.highlight=set(); self.origin=None

    def _selected(self):
        items=[i for i in self.scene_obj.selectedItems() if isinstance(i,DiagramNode)]
        if items: self.selected.emit(items[0].node.id)

    def render_project(self,p,highlight=None,origin=None):
        self.project=p;self.highlight=set(highlight or []);self.origin=origin
        self.edge_items=[];self.items_by_id={}
        self.scene_obj.clear()
        for index,stage in enumerate(STAGES):
            label=self.scene_obj.addSimpleText(stage.upper(),QtGui.QFont("DejaVu Sans",11,QtGui.QFont.Bold))
            label.setBrush(QtGui.QColor(COLORS[stage]));label.setPos(40+245*index,52)
        for n in p.nodes:
            item=DiagramNode(n,self)
            if n.id in self.highlight: item.setBrush(QtGui.QColor("#473530"))
            if n.id==origin: item.setBrush(QtGui.QColor("#74383e"))
            self.scene_obj.addItem(item);self.items_by_id[n.id]=item
        self.update_edges()
        self.scene_obj.setSceneRect(self.scene_obj.itemsBoundingRect().adjusted(-30,-25,30,35))
        self.fitInView(self.scene_obj.sceneRect(),QtCore.Qt.KeepAspectRatio)

    def update_edges(self):
        for item in self.edge_items:
            if item.scene(): self.scene_obj.removeItem(item)
        self.edge_items=[]
        for e in self.project.edges:
            if e.source not in self.items_by_id or e.target not in self.items_by_id: continue
            a=self.items_by_id[e.source].pos()+QtCore.QPointF(DiagramNode.W,DiagramNode.H/2)
            b=self.items_by_id[e.target].pos()+QtCore.QPointF(0,DiagramNode.H/2)
            mid=(a.x()+b.x())/2
            p=QtGui.QPainterPath(a)
            p.cubicTo(mid,a.y(),mid,b.y(),b.x()-7,b.y())
            highlighted=e.target in self.highlight and (e.source in self.highlight or e.source==self.origin)
            color=QtGui.QColor("#f2a858" if highlighted else "#58758f")
            item=self.scene_obj.addPath(p,QtGui.QPen(color,2.5 if highlighted else 1.5))
            item.setZValue(1); self.edge_items.append(item)
            tri=QtGui.QPolygonF([b, b+QtCore.QPointF(-9,-5),b+QtCore.QPointF(-9,5)])
            arrow=self.scene_obj.addPolygon(tri,QtGui.QPen(color),QtGui.QBrush(color))
            arrow.setZValue(2);self.edge_items.append(arrow)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"scene_obj") and not self.scene_obj.sceneRect().isEmpty():
            self.fitInView(self.scene_obj.sceneRect(),QtCore.Qt.KeepAspectRatio)

    def mouseReleaseEvent(self,event):
        super().mouseReleaseEvent(event)
        self.scene_obj.setSceneRect(self.scene_obj.itemsBoundingRect().adjusted(-30,-25,30,35))

    def wheelEvent(self,event):
        self.scale(1.12 if event.angleDelta().y()>0 else 1/1.12,1.12 if event.angleDelta().y()>0 else 1/1.12)
        event.accept()

class NodeDialog(QtWidgets.QDialog):
    def __init__(self,parent,node=None):
        super().__init__(parent); self.setWindowTitle("Editar recurso" if node else "Novo recurso")
        form=QtWidgets.QFormLayout(self)
        self.id=QtWidgets.QLineEdit(node.id if node else ""); self.id.setReadOnly(bool(node))
        self.label=QtWidgets.QLineEdit(node.label if node else "")
        self.stage=QtWidgets.QComboBox();self.stage.addItems(STAGES)
        self.critical=QtWidgets.QComboBox(); self.critical.addItems(CRITICALITIES)
        if node:
            self.stage.setCurrentText(node.stage); self.stage.setEnabled(False); self.critical.setCurrentText(node.criticality)
        form.addRow("Identificador",self.id);form.addRow("Nome",self.label)
        form.addRow("Camada",self.stage);form.addRow("Criticidade",self.critical)
        btns=QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok|QtWidgets.QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept);btns.rejected.connect(self.reject);form.addRow(btns)

class StudioWindow(QtWidgets.QMainWindow):
    def __init__(self, project=None, history_path=None, demo_root=None):
        super().__init__()
        uic.loadUi(str(Path(__file__).with_name("shell.ui")),self)
        self.setStyleSheet(STYLE)
        self.project=project or Project()
        self.history=History(history_path or Path.home()/".data-architecture-studio"/"historico.sqlite")
        self.demo_root=Path(demo_root) if demo_root else Path.home()/".data-architecture-studio"/"demonstracao"
        self.last_result=None;self.last_impact=None;self.current_file=None;self.reference_file=None;self.dirty=False
        self.build_architecture();self.build_quality();self.build_impact();self.build_history()
        self.newButton.clicked.connect(self.new_project);self.openButton.clicked.connect(self.open_project)
        self.saveButton.clicked.connect(self.save_project);self.demoButton.clicked.connect(self.load_demo)
        self.refresh()

    def info(self,msg):
        self.statusbar.showMessage(msg,10000)

    def error(self,msg):
        self.info(str(msg))
        QtWidgets.QMessageBox.warning(self,"Verificação",str(msg))

    def mark_dirty(self): self.dirty=True

    def confirm_discard(self):
        return not self.dirty or QtWidgets.QMessageBox.question(self,"Descartar alterações?",
            "Existem alterações não salvas no projeto. Deseja descartá-las?",
            QtWidgets.QMessageBox.Yes|QtWidgets.QMessageBox.No)==QtWidgets.QMessageBox.Yes

    def closeEvent(self,event):
        if self.confirm_discard(): event.accept()
        else: event.ignore()

    def new_project(self):
        if not self.confirm_discard(): return
        name,ok=QtWidgets.QInputDialog.getText(self,"Novo projeto","Nome:")
        if ok and name.strip():
            self.project=Project(name);self.reset_state(); self.refresh()

    def reset_state(self):
        self.dirty=False;self.last_result=None;self.last_impact=None;self.current_file=None;self.reference_file=None
        self.fileLabel.setText("Nenhum arquivo selecionado");self.refLabel.setText("Nenhuma referência")
        self.qualitySummary.setText("Aguardando validação");self.exportButton.setEnabled(False);self.qualityImpact.setEnabled(False)
        self.impactSummary.setText("Selecione a origem e simule o impacto.")
        fill_table(self.issueTable,[]);fill_table(self.recordsTable,[]);fill_table(self.impactTable,[])
        self.impactData=None

    def open_project(self):
        if not self.confirm_discard(): return
        filename,_=QtWidgets.QFileDialog.getOpenFileName(self,"Abrir projeto","","Projetos JSON (*.json)")
        if filename:
            try:
                self.project=Project.load(filename);self.reset_state();self.refresh();self.info("Projeto aberto.")
            except StudioError as e: self.error(e)

    def save_project(self):
        filename,_=QtWidgets.QFileDialog.getSaveFileName(self,"Salvar projeto",self.project.name+".json","Projetos JSON (*.json)")
        if filename:
            try:
                self.project.save(filename);self.dirty=False;self.info("Projeto salvo.")
            except (OSError,ValueError) as e:self.error(e)

    def load_demo(self):
        if not self.confirm_discard(): return
        try:
            self.project=generate(self.demo_root);self.reset_state();self.refresh()
            self.qNode.setCurrentText("b_matriculas")
            self.current_file=self.demo_root/"data"/"matriculas.csv"
            self.reference_file=self.demo_root/"data"/"referencias.json"
            self.fileLabel.setText(str(self.current_file.name));self.refLabel.setText(str(self.reference_file.name))
            self.info("Cenário acadêmico sintético carregado.")
        except (OSError,StudioError) as e:self.error(e)

    def build_architecture(self):
        tab=QtWidgets.QWidget(); layout=QtWidgets.QVBoxLayout(tab)
        self.archSummary=QtWidgets.QLabel()
        self.archNode=QtWidgets.QComboBox(); self.edgeFrom=QtWidgets.QComboBox();self.edgeTo=QtWidgets.QComboBox()
        layout.addWidget(self.archSummary)
        layout.addLayout(row(QtWidgets.QLabel("Recurso:"),self.archNode,button("Adicionar",self.add_node,True),
            button("Editar",self.edit_node),button("Excluir",self.remove_node),button("Ajustar zoom",self.fit_graph)))
        layout.addLayout(row(QtWidgets.QLabel("Dependência:"),self.edgeFrom,QtWidgets.QLabel("→"),self.edgeTo,
            button("Conectar",self.add_edge,True),button("Remover conexão",self.remove_edge),button("Simular impacto",self.go_impact)))
        self.graph=GraphView();layout.addWidget(self.graph,1)
        hint=QtWidgets.QLabel("Arraste os recursos para organizar o diagrama. Scroll amplia/reduz. As conexões são direcionais.")
        layout.addWidget(hint); self.graph.changed.connect(self.mark_dirty);self.graph.selected.connect(self.archNode.setCurrentText)
        self.tabs.addTab(tab,"01  Arquitetura")

    def fit_graph(self): self.graph.fitInView(self.graph.scene_obj.sceneRect(),QtCore.Qt.KeepAspectRatio)

    def add_node(self):
        d=NodeDialog(self)
        if d.exec_():
            try:
                stage=d.stage.currentText(); index=sum(n.stage==stage for n in self.project.nodes)
                self.project.add_node(Node(d.id.text(),d.label.text(),stage,d.critical.currentText(),40+STAGES.index(stage)*245,100+120*index))
                self.mark_dirty();self.refresh();self.archNode.setCurrentText(d.id.text())
            except StudioError as e:self.error(e)

    def edit_node(self):
        try:n=self.project.node(self.archNode.currentText())
        except StudioError as e:self.error(e);return
        d=NodeDialog(self,n)
        if d.exec_():
            try:
                checked=Node(n.id,d.label.text(),n.stage,d.critical.currentText(),n.x,n.y)
                n.label=checked.label;n.criticality=checked.criticality
                self.mark_dirty();self.refresh()
            except StudioError as e:self.error(e)

    def remove_node(self):
        key=self.archNode.currentText()
        if key and QtWidgets.QMessageBox.question(self,"Excluir recurso",f"Remover {key}, suas dependências e contrato?",
            QtWidgets.QMessageBox.Yes|QtWidgets.QMessageBox.No)==QtWidgets.QMessageBox.Yes:
            self.project.remove_node(key);self.mark_dirty();self.refresh()

    def add_edge(self):
        try:self.project.add_edge(self.edgeFrom.currentText(),self.edgeTo.currentText());self.mark_dirty();self.refresh()
        except StudioError as e:self.error(e)

    def remove_edge(self):
        try:self.project.remove_edge(self.edgeFrom.currentText(),self.edgeTo.currentText());self.mark_dirty();self.refresh()
        except StudioError as e:self.error(e)

    def go_impact(self):
        self.iNode.setCurrentText(self.archNode.currentText());self.tabs.setCurrentIndex(2);self.simulate()

    def build_quality(self):
        tab=QtWidgets.QWidget();layout=QtWidgets.QVBoxLayout(tab)
        self.qNode=QtWidgets.QComboBox()
        self.saveContract=button("Aplicar contrato ao recurso",self.apply_contract,True)
        layout.addLayout(row(QtWidgets.QLabel("Recurso:"),self.qNode,self.saveContract))
        splitter=QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        left=QtWidgets.QGroupBox("Contrato JSON editável");ll=QtWidgets.QVBoxLayout(left)
        self.contractEdit=QtWidgets.QPlainTextEdit();self.contractEdit.setFont(QtGui.QFont("DejaVu Sans Mono",11))
        ll.addWidget(self.contractEdit);splitter.addWidget(left)
        right=QtWidgets.QGroupBox("Pré-validação do lote");rr=QtWidgets.QVBoxLayout(right)
        self.fileLabel=QtWidgets.QLabel("Nenhum arquivo selecionado");self.refLabel=QtWidgets.QLabel("Nenhuma referência")
        rr.addLayout(row(button("Escolher CSV / JSON / TXT",self.choose_file),self.fileLabel))
        rr.addLayout(row(button("Referências JSON",self.choose_references),self.refLabel))
        self.runButton=button("Validar lote",self.run_validation,True)
        self.exportButton=button("Exportar resultado",self.export);self.exportButton.setEnabled(False)
        self.qualityImpact=button("Visualizar impacto",self.quality_to_impact);self.qualityImpact.setEnabled(False)
        rr.addLayout(row(self.runButton,self.exportButton,self.qualityImpact))
        self.qualitySummary=QtWidgets.QLabel("Aguardando validação");self.qualitySummary.setWordWrap(True);rr.addWidget(self.qualitySummary)
        self.issueFilter=QtWidgets.QLineEdit();self.issueFilter.setPlaceholderText("Filtrar regra, campo ou severidade")
        self.issueFilter.textChanged.connect(self.filter_issues)
        rr.addWidget(self.issueFilter)
        choices=QtWidgets.QTabWidget()
        self.issueTable=table(["Registro","Campo","Regra","Severidade","Ocorrência"]);choices.addTab(self.issueTable,"Ocorrências")
        records=QtWidgets.QWidget();rl=QtWidgets.QVBoxLayout(records)
        self.recordMode=QtWidgets.QComboBox();self.recordMode.addItems(["Quarentena","Aprovados"])
        self.recordMode.currentTextChanged.connect(self.refresh_records)
        self.recordsTable=table(["Registro","Motivos","Dados"]);rl.addWidget(self.recordMode);rl.addWidget(self.recordsTable,1)
        choices.addTab(records,"Registros");rr.addWidget(choices,1)
        splitter.addWidget(right);splitter.setSizes([460,850]);layout.addWidget(splitter,1)
        self.tabs.addTab(tab,"02  Contratos e qualidade")
        self.qNode.currentTextChanged.connect(self.show_contract)

    def show_contract(self,key):
        c=self.project.contracts.get(key,{"name":f"contrato_{key or 'novo'}","extra_columns":"reject",
                  "fields":[{"name":"id","type":"string","required":True,"unique":True}]})
        self.contractEdit.setPlainText(json.dumps(c,ensure_ascii=False,indent=2))

    def apply_contract(self):
        try:
            self.project.set_contract(self.qNode.currentText(),json.loads(self.contractEdit.toPlainText()))
            self.mark_dirty();self.archSummary.setText(f"{len(self.project.nodes)} recursos  |  {len(self.project.edges)} dependências  |  {len(self.project.contracts)} contratos");self.info("Contrato válido e atualizado.")
        except (ValueError,StudioError) as e:self.error(e)

    def choose_file(self):
        path,_=QtWidgets.QFileDialog.getOpenFileName(self,"Arquivo de dados","","Dados (*.csv *.txt *.json)")
        if path: self.current_file=Path(path);self.fileLabel.setText(self.current_file.name)

    def choose_references(self):
        path,_=QtWidgets.QFileDialog.getOpenFileName(self,"Referências","","JSON (*.json)")
        if path: self.reference_file=Path(path);self.refLabel.setText(self.reference_file.name)

    def run_validation(self):
        self.last_result=None;self.last_impact=None;self.exportButton.setEnabled(False);self.qualityImpact.setEnabled(False)
        self.qualitySummary.setText("Validando…");fill_table(self.issueTable,[]);fill_table(self.recordsTable,[])
        try:
            key=self.qNode.currentText();self.project.node(key)
            if not self.current_file: raise StudioError("Selecione um arquivo de dados.")
            c=Contract.from_dict(json.loads(self.contractEdit.toPlainText()))
            self.project.set_contract(key,c.to_dict());self.mark_dirty()
            self.archSummary.setText(f"{len(self.project.nodes)} recursos  |  {len(self.project.edges)} dependências  |  {len(self.project.contracts)} contratos")
            if self.reference_file:
                refs=json.loads(self.reference_file.read_text(encoding="utf-8"))
                if not isinstance(refs,dict): raise StudioError("Referências devem ser um objeto JSON de listas.")
            else: refs={}
            result=Validator(c,refs).validate(*read_records(self.current_file))
            self.history.record(key,self.current_file,result)
            self.last_result=result
            self.last_impact=impact_summary(self.project,key) if result.summary["status"]=="BLOQUEADO" else None
            s=result.summary
            rate=f"{s['taxa_aprovacao']:.2f}%" if s["taxa_aprovacao"] is not None else "N/D"
            self.qualitySummary.setText(f"{key} / {self.current_file.name}\n{s['status']}    •    {s['total']} registros    •    {s['aprovados']} aprovados    •    "
                f"{s['quarentena']} em quarentena    •    {rate}\n"
                f"{s['erros']} erros / {s['avisos']} avisos. Impacto potencial: {self.last_impact['total'] if self.last_impact else 0} recursos.")
            self.filter_issues();self.refresh_records()
            self.exportButton.setEnabled(True);self.qualityImpact.setEnabled(self.last_impact is not None);self.mark_dirty();self.refresh_history();self.info("Validação concluída; origem preservada.")
        except (OSError,ValueError,StudioError) as e:
            self.qualitySummary.setText("Validação não realizada.");self.error(e)

    def quality_to_impact(self):
        if not self.last_impact or not self.last_result: return
        self.iNode.setCurrentText(self.last_impact["origem"])
        self.scenario.setCurrentIndex(1 if any(i.code.startswith("SCHEMA_") for i in self.last_result.issues) else 0)
        self.tabs.setCurrentIndex(2);self.simulate()

    def filter_issues(self):
        query=self.issueFilter.text().casefold().strip()
        items=self.last_result.issues if self.last_result else []
        rows=[(i.row or "Lote",i.field,i.code,i.severity,i.message) for i in items
              if query in " ".join([str(i.row or "Lote"),i.field,i.code,i.severity,i.message]).casefold()]
        fill_table(self.issueTable,rows[:5000])
        self.issueTable.setToolTip(f"{len(rows)} ocorrências filtradas; até 5.000 exibidas. Exportação integral.")

    def refresh_records(self):
        if self.last_result is None: return
        if self.recordMode.currentText()=="Quarentena":
            rows=[(r["linha"],", ".join(r["motivos"]),json.dumps(r["dados"],ensure_ascii=False)) for r in self.last_result.quarantined]
        else:
            rows=[(n,"",json.dumps(r,ensure_ascii=False)) for n,r in enumerate(self.last_result.accepted,1)]
        fill_table(self.recordsTable,rows[:500])
        self.recordsTable.setToolTip(f"{len(rows)} registros; até 500 exibidos, exportação integral.")

    def export(self):
        if self.last_result is None: return
        parent=QtWidgets.QFileDialog.getExistingDirectory(self,"Pasta de destino")
        if parent:
            name=QtCore.QDateTime.currentDateTime().toString("yyyyMMdd_HHmmss_zzz")
            try:
                path=export_result(self.last_result,Path(parent)/("validacao_"+name),self.last_impact)
                self.info(f"Exportação concluída: {path}")
            except (OSError,StudioError) as e:self.error(e)

    def build_impact(self):
        tab=QtWidgets.QWidget();layout=QtWidgets.QVBoxLayout(tab)
        self.iNode=QtWidgets.QComboBox(); self.scenario=QtWidgets.QComboBox();self.scenario.addItems(["Falha de processamento","Mudança incompatível de esquema"])
        layout.addLayout(row(QtWidgets.QLabel("Origem:"),self.iNode,self.scenario,button("Simular",self.simulate,True),
            button("Exportar impacto",self.export_impact)))
        self.impactSummary=QtWidgets.QLabel("Selecione a origem e simule o impacto."); self.impactSummary.setWordWrap(True);layout.addWidget(self.impactSummary)
        split=QtWidgets.QSplitter(QtCore.Qt.Vertical)
        self.impactGraph=GraphView();split.addWidget(self.impactGraph)
        self.impactGraph.setInteractive(False)
        self.impactTable=table(["Recurso","Camada","Criticidade","Saltos","Caminho mais curto"]);split.addWidget(self.impactTable)
        split.setSizes([420,180]);layout.addWidget(split,1)
        self.tabs.addTab(tab,"03  Análise de impacto")
        self.impactData=None

    def simulate(self):
        try:
            key=self.iNode.currentText();data=impact_summary(self.project,key);data["cenario"]=self.scenario.currentText()
            data["recomendacao"]=("Revisar compatibilidade do contrato, testar consumidores em sandbox e versionar a alteração."
                  if self.scenario.currentIndex()==1 else
                  "Investigar a origem, validar o lote corrigido e coordenar a recuperação com os consumidores.")
            self.impactData=data
            self.impactSummary.setText(f"{data['total']} recursos potencialmente afetados   •   {data['criticos']} críticos   •   "
                f"{data['gold']} Gold   •   {data['consumo']} consumo\n"
                f"Ação recomendada: {data['recomendacao']}")
            fill_table(self.impactTable,[(r["label"],r["stage"],r["criticality"],r["distance"]," → ".join(r["path"])) for r in data["detalhes"]])
            self.impactGraph.render_project(self.project,[r["id"] for r in data["detalhes"]],key)
        except StudioError as e:self.error(e)

    def export_impact(self):
        if self.impactData is None: self.error("Simule um cenário antes de exportar.");return
        name,_=QtWidgets.QFileDialog.getSaveFileName(self,"Exportar impacto","impacto.json","JSON (*.json)")
        if name:
            try:atomic_json(Path(name),self.impactData);self.info("Impacto exportado.")
            except (OSError,ValueError) as e:self.error(e)

    def build_history(self):
        tab=QtWidgets.QWidget();layout=QtWidgets.QVBoxLayout(tab)
        layout.addWidget(QtWidgets.QLabel("Histórico SQLite local: métricas, arquivo e hash; sem replicar registros de origem."))
        layout.addLayout(row(button("Atualizar histórico",self.refresh_history)))
        self.historyTable=table(["ID","Data UTC","Recurso","Arquivo","Status","Total","Aprovados","Quarentena","SHA-256"])
        layout.addWidget(self.historyTable);self.tabs.addTab(tab,"04  Histórico")

    def refresh_history(self):
        fill_table(self.historyTable,[(r["id"],r["timestamp"],r["node"],r["filename"],r["summary"]["status"],r["summary"]["total"],
            r["summary"]["aprovados"],r["summary"]["quarentena"],r["sha256"]) for r in self.history.list()])

    def refresh(self):
        keys=[n.id for n in self.project.nodes]
        for box in [self.archNode,self.edgeFrom,self.edgeTo,self.qNode,self.iNode]:
            prev=box.currentText();box.blockSignals(True);box.clear();box.addItems(keys)
            if prev in keys:box.setCurrentText(prev)
            box.blockSignals(False)
        self.projectLabel.setText(self.project.name+"   ·   "+str(len(self.project.nodes))+" recursos")
        self.archSummary.setText(f"{len(self.project.nodes)} recursos  |  {len(self.project.edges)} dependências  |  {len(self.project.contracts)} contratos")
        self.graph.render_project(self.project)
        self.impactGraph.render_project(self.project)
        self.impactData=None;fill_table(self.impactTable,[])
        self.impactSummary.setText("Selecione a origem e simule o impacto.")
        self.show_contract(self.qNode.currentText());self.refresh_history()

def main(argv=None):
    import argparse,sys
    parser=argparse.ArgumentParser(description="Data Architecture & Contract Studio")
    parser.add_argument("--demo",action="store_true",help="Carrega cenário acadêmico sintético")
    parser.add_argument("--project",type=Path)
    parser.add_argument("--smoke-test",action="store_true",help="Testa o cenário demo pelo ponto de entrada Qt e encerra")
    parser.add_argument("--history",type=Path)
    parser.add_argument("--demo-root",type=Path)
    args=parser.parse_args(argv)
    if args.smoke_test and not (args.demo and args.history and args.demo_root):
        parser.error("--smoke-test requer --demo, --history e --demo-root em diretório de teste")
    app=QtWidgets.QApplication(sys.argv[:1])
    win=StudioWindow(Project.load(args.project) if args.project else None,args.history,args.demo_root)
    if args.demo:win.load_demo()
    win.show()
    if args.smoke_test:
        def smoke():
            try:
                win.tabs.setCurrentIndex(1);win.run_validation()
                assert win.last_result.summary["aprovados"]==109
                assert win.last_result.summary["quarentena"]==11
                win.quality_to_impact()
                assert win.impactData["total"]==5 and win.impactTable.rowCount()==5
                assert not win.grab().isNull()
                print("Smoke Qt: demonstração, validação, impacto e renderização aprovados.")
                win.dirty=False;app.exit(0)
            except Exception as exc:
                print(f"Smoke Qt falhou: {exc}",file=sys.stderr);win.dirty=False;app.exit(1)
        # Evita caixa modal em infra headless; propaga o erro para o código de saída.
        def smoke_error(msg): raise StudioError(str(msg))
        win.error=smoke_error
        QtCore.QTimer.singleShot(0,smoke)
    return app.exec_()
