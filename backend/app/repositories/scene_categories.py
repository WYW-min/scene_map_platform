from __future__ import annotations

from dataclasses import dataclass
from threading import RLock

from app.domains.scene_categories import normalize_name


@dataclass(frozen=True)
class ProjectRecord:
    id: int
    name: str
    owner_name: str
    status: str


@dataclass
class Level1Record:
    id: int
    project_id: int
    name: str
    definition: str
    sort_order: int
    deleted: bool = False


@dataclass
class Level2Record:
    id: int
    level_1_id: int
    name: str
    definition: str
    sort_order: int
    deleted: bool = False


@dataclass
class Level3Record:
    id: int
    level_2_id: int
    name: str
    definition: str
    keywords: list[str]
    area: str
    remark: str
    sort_order: int
    deleted: bool = False


@dataclass(frozen=True)
class SceneCategoryFlatRecord:
    project: ProjectRecord
    level_1: Level1Record
    level_2: Level2Record
    level_3: Level3Record


class LocalSceneCategoryRepository:
    def __init__(self) -> None:
        self._lock = RLock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._projects: dict[int, ProjectRecord] = {}
            self._level_1: dict[int, Level1Record] = {}
            self._level_2: dict[int, Level2Record] = {}
            self._level_3: dict[int, Level3Record] = {}
            self._next_level_1_id = 1
            self._next_level_2_id = 1
            self._next_level_3_id = 1
            self._seed()

    def _seed(self) -> None:
        self._projects = {
            1: ProjectRecord(1, "客服语义场景地图", "王运营", "enabled"),
            2: ProjectRecord(2, "商家风控场景地图", "李运营", "enabled"),
            3: ProjectRecord(3, "售后体验场景地图", "赵运营", "disabled"),
        }
        service = self.create_level_1(1, "交易服务", "围绕订单、支付、物流等交易链路的服务场景")
        order = self.create_level_2(service.id, "订单咨询", "用户对订单状态和履约进度的咨询")
        self.create_level_3(
            order.id,
            "物流进度查询",
            "识别用户查询物流节点、派送状态和预计送达时间的表达",
            ["物流", "派送", "签收"],
            "中国大陆",
            "原型内置样例",
        )
        after_sales = self.create_level_2(service.id, "售后处理", "退换货、退款和补偿类处理场景")
        self.create_level_3(
            after_sales.id,
            "退换货协商",
            "识别用户围绕退货、换货和补偿方案的协商诉求",
            ["退货", "换货", "退款"],
            "中国大陆",
            "原型内置样例",
        )
        account = self.create_level_1(1, "账号服务", "登录、认证和账号资料维护相关场景")
        login = self.create_level_2(account.id, "登录与认证", "验证码、登录失败、身份核验等问题")
        self.create_level_3(
            login.id,
            "验证码异常",
            "识别验证码收不到、过期、校验失败等问题",
            ["验证码", "登录", "认证"],
            "中国非大陆",
            "原型内置样例",
        )
        risk = self.create_level_1(2, "风险识别", "商家和交易风险识别相关场景")
        abnormal_trade = self.create_level_2(risk.id, "异常交易", "识别异常订单、异常补贴和异常履约")
        self.create_level_3(
            abnormal_trade.id,
            "薅羊毛识别",
            "识别集中下单、异常优惠使用和疑似套利行为",
            ["套利", "优惠", "异常订单"],
            "海外",
            "原型内置样例",
        )

    def list_projects(self) -> list[ProjectRecord]:
        return sorted(self._projects.values(), key=lambda item: item.id)

    def get_project(self, project_id: int) -> ProjectRecord | None:
        return self._projects.get(project_id)

    def list_flat(
        self,
        *,
        project_id: int | None = None,
        level_1_name: str | None = None,
        level_2_name: str | None = None,
        level_3_name: str | None = None,
        area: str | None = None,
    ) -> list[SceneCategoryFlatRecord]:
        rows: list[SceneCategoryFlatRecord] = []
        for level_3 in self._level_3.values():
            if level_3.deleted:
                continue
            level_2 = self._level_2.get(level_3.level_2_id)
            if level_2 is None or level_2.deleted:
                continue
            level_1 = self._level_1.get(level_2.level_1_id)
            if level_1 is None or level_1.deleted:
                continue
            project = self._projects.get(level_1.project_id)
            if project is None:
                continue
            if project_id is not None and project.id != project_id:
                continue
            if area and level_3.area != area:
                continue
            if level_1_name and normalize_name(level_1_name) not in normalize_name(level_1.name):
                continue
            if level_2_name and normalize_name(level_2_name) not in normalize_name(level_2.name):
                continue
            if level_3_name and normalize_name(level_3_name) not in normalize_name(level_3.name):
                continue
            rows.append(SceneCategoryFlatRecord(project, level_1, level_2, level_3))
        return sorted(
            rows,
            key=lambda row: (
                row.project.id,
                row.level_1.sort_order,
                row.level_2.sort_order,
                row.level_3.sort_order,
            ),
        )

    def list_level_1(self, project_id: int) -> list[Level1Record]:
        return sorted(
            [
                item
                for item in self._level_1.values()
                if item.project_id == project_id and not item.deleted
            ],
            key=lambda item: item.sort_order,
        )

    def list_level_2(self, level_1_id: int) -> list[Level2Record]:
        return sorted(
            [
                item
                for item in self._level_2.values()
                if item.level_1_id == level_1_id and not item.deleted
            ],
            key=lambda item: item.sort_order,
        )

    def get_level_1(self, level_1_id: int) -> Level1Record | None:
        item = self._level_1.get(level_1_id)
        return None if item is None or item.deleted else item

    def get_level_2(self, level_2_id: int) -> Level2Record | None:
        item = self._level_2.get(level_2_id)
        return None if item is None or item.deleted else item

    def get_level_3(self, level_3_id: int) -> Level3Record | None:
        item = self._level_3.get(level_3_id)
        return None if item is None or item.deleted else item

    def find_level_1(self, project_id: int, name: str) -> Level1Record | None:
        normalized = normalize_name(name)
        return next(
            (
                item
                for item in self._level_1.values()
                if item.project_id == project_id
                and not item.deleted
                and normalize_name(item.name) == normalized
            ),
            None,
        )

    def find_level_2(self, level_1_id: int, name: str) -> Level2Record | None:
        normalized = normalize_name(name)
        return next(
            (
                item
                for item in self._level_2.values()
                if item.level_1_id == level_1_id
                and not item.deleted
                and normalize_name(item.name) == normalized
            ),
            None,
        )

    def find_level_3(self, level_2_id: int, name: str) -> Level3Record | None:
        normalized = normalize_name(name)
        return next(
            (
                item
                for item in self._level_3.values()
                if item.level_2_id == level_2_id
                and not item.deleted
                and normalize_name(item.name) == normalized
            ),
            None,
        )

    def create_level_1(self, project_id: int, name: str, definition: str) -> Level1Record:
        item = Level1Record(
            id=self._next_level_1_id,
            project_id=project_id,
            name=name.strip(),
            definition=definition.strip(),
            sort_order=len(self.list_level_1(project_id)) + 1,
        )
        self._level_1[item.id] = item
        self._next_level_1_id += 1
        return item

    def create_level_2(self, level_1_id: int, name: str, definition: str) -> Level2Record:
        item = Level2Record(
            id=self._next_level_2_id,
            level_1_id=level_1_id,
            name=name.strip(),
            definition=definition.strip(),
            sort_order=len(self.list_level_2(level_1_id)) + 1,
        )
        self._level_2[item.id] = item
        self._next_level_2_id += 1
        return item

    def create_level_3(
        self,
        level_2_id: int,
        name: str,
        definition: str,
        keywords: list[str],
        area: str,
        remark: str,
    ) -> Level3Record:
        item = Level3Record(
            id=self._next_level_3_id,
            level_2_id=level_2_id,
            name=name.strip(),
            definition=definition.strip(),
            keywords=keywords,
            area=area,
            remark=remark.strip(),
            sort_order=sum(
                1
                for purpose in self._level_3.values()
                if purpose.level_2_id == level_2_id and not purpose.deleted
            )
            + 1,
        )
        self._level_3[item.id] = item
        self._next_level_3_id += 1
        return item

    def update_level_3(
        self,
        level_3_id: int,
        *,
        name: str,
        definition: str,
        keywords: list[str],
        area: str,
        remark: str,
    ) -> Level3Record:
        item = self._level_3[level_3_id]
        item.name = name.strip()
        item.definition = definition.strip()
        item.keywords = keywords
        item.area = area
        item.remark = remark.strip()
        return item

    def soft_delete_level_3(self, level_3_id: int) -> None:
        self._level_3[level_3_id].deleted = True


scene_category_repository = LocalSceneCategoryRepository()
