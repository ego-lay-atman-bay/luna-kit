"""TypedDict types for arenasettings.json, arenasettings_dd.json and
arenaqtesettings.json.

Checked against game versions 4.6.0-5.9.0, 6.0.0, 6.7.0,
7.3.0, 7.5.0, 7.6.0, 8.0.0, 8.5.0, 9.1.0, 9.3.0, 9.5.0, 9.7.0, 10.1.0, 10.7.0,
11.3.0 and 11.6.0.
The dd data is in defaultGameCampaign.json under the "Arena" key (type: ArenaDDType)
up to 10.1.0, and in arenasettings_dd.json from 10.7.0.

QTE settings: inline on each boss in 5.6.0-5.8.0; from 5.9.0 each boss names a
preset (QTEPreset) in arenaqtesettings.json.

 This is not an exhaustive
version diff as many versions were skipped.

NotRequired marks a key that is absent from at least one entry. "Added in X" means
X is the first version in this set that has it; versions between 6.0.0 and 6.7.0
were not available.
"""

from typing import NotRequired, TypedDict

# QTE (shared by inline boss settings and arenaqtesettings.json)


class ActionBarType(TypedDict):
    BarType: int
    Weight: float
    BasicWidth: float
    CritWidth: float
    Loot: str
    LootCount: int
    CappingType: int
    CappingAmount: int
    IconScale: float
    # Presets only; added in 6.7.0
    HaveCritZone: NotRequired[bool]
    EffectType: NotRequired[int]
    EffectValue: NotRequired[float]


class ActionStageType(TypedDict):
    Progress: float
    MinBlankBars: int
    ExtraBlankChance: float


# arenasettings.json  (root type: ArenaSettingsType)


class ArenaPonyType(TypedDict):
    Pony: str
    Scale: float
    RotationX: float
    RotationY: float
    PosZ: float
    Mirror: bool
    SpawnAnimation: str
    Animations: list[str]
    VictoryAnimations: list[str]
    DefeatAnimations: list[str]
    # Added in 5.6.0; some minions still lack it
    BossId: NotRequired[str]


class BossType(TypedDict):
    ID: str
    TrackingID: int
    CanRetreat: bool
    BossPony: ArenaPonyType
    BossIdleAnimations: list[str]
    MinionIdleAnimations: list[str]
    # 4.6.0-4.7.0 only (replaced by MinionPonies)
    MinionPony: NotRequired[ArenaPonyType]
    # Added in 4.8.0
    MinionPonies: NotRequired[list[ArenaPonyType]]
    BackgroundImage: NotRequired[str]  # on EventParametersType before 4.8.0
    BackgroundImageFrame: NotRequired[str]  # on EventParametersType before 4.8.0
    # Added in 5.6.0
    ActionBoss: NotRequired[bool]
    Music: NotRequired[str]
    # 5.6.0-5.8.0 only (inline QTE settings, replaced by QTEPreset)
    ActionBars: NotRequired[list[ActionBarType]]
    ActionStages: NotRequired[list[ActionStageType]]
    ActionHitsNum: NotRequired[int]
    ActionGapMin: NotRequired[int]
    ActionGapMax: NotRequired[int]
    ActionBossSpeed: NotRequired[float]
    ActionBossPointerSpeed: NotRequired[float]
    ActionCritChance: NotRequired[float]
    ActionCritMultiplier: NotRequired[int]
    # Added in 5.9.0; "" when the boss has no preset
    QTEPreset: NotRequired[str]


class ClickerDisplayDataType(TypedDict):
    TutorialClicks: int
    ClickSound: str
    CooldownObject: str
    ActiveObject: str


class LeaderboardBossType(TypedDict):
    BossId: str
    Cooldown: int
    SkipCost: int


class EventParametersType(TypedDict):
    TLS_ID: str
    CurrencyName: str
    CurrencyIapName: str
    CurrencyIcon: str
    CurrencyIconFreemBar: str
    PowerIcon: str
    UsedSet: str
    Music: str
    MainPony: ArenaPonyType
    Helpers: list[ArenaPonyType]
    # 4.6.0-4.7.0 only (moved to BossType)
    BackgroundImage: NotRequired[str]
    BackgroundImageFrame: NotRequired[str]
    # Added in 4.8.0
    ClickerDisplayData: NotRequired[ClickerDisplayDataType]
    # Added in 5.6.0
    LeaderboardBosses: NotRequired[list[LeaderboardBossType]]
    # Added in 6.7.0
    LeaderboardCurrency: NotRequired[str]
    # Added in 9.7.0
    Bosses: NotRequired[list[BossType]]


class ClickerPonyType(TypedDict):
    Pony: str
    Scale: float
    RotationX: float
    RotationY: float
    PosZ: float
    Mirror: bool
    SpawnAnimation: str
    IdleAnimations: list[str]
    HitAnimations: list[str]


class ClickerHelperType(TypedDict):
    PowerBonus: int
    Pony: ClickerPonyType


class HitCurrencyRewardType(TypedDict):
    Chance: float
    Min: int
    Max: int


class ItemAmountType(TypedDict):
    Item: str
    Amount: int


class ClickerRewardType(TypedDict):
    RemainingHP: int
    Reward: ItemAmountType
    AltReward: ItemAmountType


class UpgradeType(TypedDict):
    Kind: int
    Cost: int
    Amount: int


class GameLBPrizeType(TypedDict):
    Main: str
    Amount: int
    AmountMax: int
    weight: int  # lowercase in the data


class InfiniteBlitzPrizeType(TypedDict):
    Main: str
    Amount: int


class ClickerBossType(TypedDict):
    TLS_ID: str
    TrackingID: int
    BossHP: int
    BasePower: int
    BaseEnergy: int
    BaseCooldown: int
    CurrencyName: str
    CurrencyIapName: str
    CurrencyIcon: str
    CurrencyIconFreemBar: str
    PowerIcon: str
    QuestScreenImage: str
    BackgroundImage: str
    BackgroundImageFrame: str
    MainPony: ClickerPonyType
    BossPony: ClickerPonyType
    Helpers: list[ClickerHelperType]
    Upgrades: list[UpgradeType]
    Rewards: list[ClickerRewardType]
    HitCurrencyRewards: list[HitCurrencyRewardType]
    HitParticle: str
    HitFinalParticle: str
    HitFlyingParticle: str
    HitParticleSpeed: int

    # Added in 5.4.0
    MusicName: NotRequired[str]
    # Added in 7.3.0
    BossHP2nd: NotRequired[int]
    BossPony2nd: NotRequired[ClickerPonyType]
    Helpers2nd: NotRequired[list[ClickerHelperType]]
    BackgroundImage2nd: NotRequired[str]
    BackgroundImageFrame2nd: NotRequired[str]

    # Added in 9.1.0
    BossPonyLb: NotRequired[ClickerPonyType]
    HelpersLB: NotRequired[list[ClickerHelperType]]
    StartPowerLB: NotRequired[int]
    TimeLBOneGame: NotRequired[int]
    GameLBCooldown: NotRequired[int]
    GameLBSkipCost: NotRequired[int]
    GameLBPrizes: NotRequired[list[GameLBPrizeType]]
    GameLBMaxCircle: NotRequired[int]
    GameLBHitAccuracy: NotRequired[float]
    GameLBHitCenterMultiplier: NotRequired[float]
    GameLBIdealBonusMaxValue: NotRequired[int]
    GameLBSpawnTimeMin: NotRequired[float]
    GameLBSpawnTimeMax: NotRequired[float]
    GameLBSpawnTimeSpeedStep: NotRequired[float]
    GameLBFastTapEarnPower: NotRequired[int]
    GameLBFastTapHitsForPrize: NotRequired[int]
    GameLBFastTapScoreMultiplier: NotRequired[float]
    GameLBFastTapTimeToEndGame: NotRequired[float]

    # Added in 9.3.0
    InfiniteBlitzPrizes: NotRequired[list[InfiniteBlitzPrizeType]]
    InfiniteBlitzBaseValueBonus: NotRequired[int]
    InfiniteBlitzStepValueBonus: NotRequired[int]


class ArenaSettingsType(TypedDict):
    Bosses: list[BossType]
    Parameters: list[EventParametersType]
    # Added in 5.1.0
    ClickerBosses: NotRequired[list[ClickerBossType]]


# arenasettings_dd.json  (root type: ArenaSettingsDDType)


class ClickerBonusType(TypedDict):
    ActivationDurationMin: float
    ActivationDurationMax: float
    ActivationCooldownMin: int
    ActivationCooldownMax: int
    MaxClicksPerActivation: int
    CurrencyPerClick: int
    CurrencyCapping: int
    CurrencyCooldownMinutes: int


class BossDDType(TypedDict):
    ID: str
    BossHP: int
    MinionHP: int
    MinionsBeforeBoss: int
    MinionCurrencyReward: int
    TimeMinutes: int
    CurrencyCappings: list[int]
    # Added in 4.8.0
    ClickerBonus: NotRequired[ClickerBonusType]


class CostumeUpgradeType(TypedDict):
    Bonus: int
    Cost: int
    NewCostume: bool


class ConversionMilestoneType(TypedDict):
    Currency: int
    Gems: int


class ChangelingUpgradeType(TypedDict):
    ID: str
    Power: int


class EventParametersDDType(TypedDict):
    TLS_ID: str
    MainPonyBasePower: int
    HelperPowers: list[int]
    HelmUpgrades: list[CostumeUpgradeType]
    ArmorUpgrades: list[CostumeUpgradeType]
    ConversionMilestones: list[ConversionMilestoneType]
    # First seen in 8.0.0 (some entries), absent in 8.5.0, then all from 9.1.0
    ChangelingUPG: NotRequired[list[ChangelingUpgradeType]]
    # Added in 9.7.0
    Bosses: NotRequired[list[BossDDType]]


class ClickerHelperDDType(TypedDict):
    PowerBonus: int


class ClickerBossDDType(TypedDict):
    TLS_ID: str
    BossHP: int
    BasePower: int
    BaseEnergy: int
    BaseCooldown: int
    Helpers: list[ClickerHelperDDType]
    Upgrades: list[UpgradeType]
    Rewards: list[ClickerRewardType]
    HitCurrencyRewards: list[HitCurrencyRewardType]
    ConversionMilestones: list[ConversionMilestoneType]
    # Added in 7.3.0
    BossHP2nd: NotRequired[int]
    Helpers2nd: NotRequired[list[ClickerHelperDDType]]
    # Added in 9.1.0
    HelpersLB: NotRequired[list[ClickerHelperDDType]]


class ArenaDDType(TypedDict):
    Bosses: list[BossDDType]
    Parameters: list[EventParametersDDType]
    # Added in 5.1.0
    ClickerBosses: NotRequired[list[ClickerBossDDType]]


class ArenaSettingsDDType(TypedDict):
    Arena: ArenaDDType


# arenaqtesettings.json  (root type: ArenaQTESettingsType), added in 5.9.0


class QTEPresetType(TypedDict):
    ID: str
    ActionBars: list[ActionBarType]
    ActionStages: list[ActionStageType]
    ActionHitsNum: int
    ActionGapMin: int
    ActionGapMax: int
    ActionBossSpeed: float
    ActionCritChance: float
    ActionCritMultiplier: int
    # 5.9.0-6.0.0 only
    ActionBossPointerSpeed: NotRequired[float]
    # Added in 6.7.0
    ActionBossPointerForwardSpeed: NotRequired[float]
    ActionBossPointerBackwardSpeed: NotRequired[float]


class ArenaQTESettingsType(TypedDict):
    Presets: list[QTEPresetType]
