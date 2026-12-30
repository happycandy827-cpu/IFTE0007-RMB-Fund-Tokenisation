// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;

import "@openzeppelin/contracts@5.0.2/utils/cryptography/EIP712.sol";
import "@openzeppelin/contracts@5.0.2/utils/cryptography/ECDSA.sol";
import "@openzeppelin/contracts@5.0.2/utils/ReentrancyGuard.sol";
import "@openzeppelin/contracts@5.0.2/token/ERC20/utils/SafeERC20.sol";
import "./HKRMBFundShare.sol";
import "./MockRMBCash.sol";

/// @notice Academic simulation; all RMB amounts and deposits are synthetic.
/// @dev EIP-712 domain binds chain and controller. The structs additionally
///      include explicit chain/target/action/token/config fields for auditability.
contract HKRMBRedemptionController is EIP712, ReentrancyGuard {
    using SafeERC20 for MockRMBCash;

    uint256 public constant INITIAL_CASH_CENTS = 2_500_000;
    uint256 public constant INITIAL_OVERNIGHT_CENTS = 2_000_000;
    uint256 public constant INITIAL_TERM_CENTS = 5_500_000;
    uint256 public constant TERM_INTEREST_CENTS = 3_000;
    uint256 public constant INITIAL_A_SHARES = 60_000 * 1e6;
    uint256 public constant INITIAL_B_SHARES = 40_000 * 1e6;
    uint256 public constant PRICE_SCALE = 1e8;
    uint256 public constant PAYMENT_DENOMINATOR = 1e12;
    uint256 public constant CONFIG_VERSION = 1;
    uint64 public constant MAX_VALUATION_AGE = 2 days;
    uint64 public constant ABORT_DELAY = 1 days;
    bytes32 public constant SETTLE_ACTION = keccak256("SETTLE_REDEMPTION_V2");
    bytes32 public constant MATURITY_ACTION = keccak256("RECORD_MATURITY_V2");
    bytes32 public constant ABORT_ACTION = keccak256("PRELAUNCH_ABORT_V2");
    bytes32 public constant TERM_CLAIM = keccak256("HKRMB_V2_INITIAL_TERM_CLAIM");
    bytes32 public constant OVERNIGHT_CLAIM = keccak256("HKRMB_V2_INITIAL_OVERNIGHT_CLAIM");

    bytes32 private constant SETTLEMENT_TYPEHASH = keccak256(
        "SettlementIntent(uint256 chainId,address target,bytes32 action,address shareToken,address cashToken,uint256 requestId,address holder,address recipient,uint256 shares,uint256 cashCents,uint256 valuationVersion,bytes32 evidenceHash,uint256 expiry,uint256 nonce,uint256 configVersion)"
    );
    bytes32 private constant MATURITY_TYPEHASH = keccak256(
        "MaturityIntent(uint256 chainId,address target,bytes32 action,address shareToken,address cashToken,bytes32 claimId,uint256 principalCents,uint256 interestCents,bytes32 arrivalEvidenceHash,uint256 expiry,uint256 nonce,uint256 configVersion)"
    );
    bytes32 private constant ABORT_TYPEHASH = keccak256(
        "AbortIntent(uint256 chainId,address target,bytes32 action,address cashToken,address funder,uint256 cashCents,uint256 readyAt,uint256 expiry,uint256 nonce,uint256 configVersion)"
    );

    enum Lifecycle { Unfunded, Funded, Open, Aborted }
    enum RequestStatus { None, Pending, Cancelled, Settled }

    struct Roles {
        address funder;
        address investorA;
        address investorB;
        address valuationPublisher;
        address humanApprover;
        address gateSigner;
        address executor;
        address abortGuardian;
    }
    struct Valuation {
        uint64 pricingDateUTC;
        uint64 publishedAt;
        uint64 validUntil;
        uint256 version;
        uint256 navE8;
        bytes32 evidenceHash;
        bool active;
    }
    struct RedemptionRequest {
        address holder;
        address recipient;
        uint256 shares;
        RequestStatus status;
        uint256 nextNonce;
        bytes32 approvedDigest;
        uint256 approvedCashCents;
        uint256 approvedVersion;
        uint256 approvalExpiry;
    }
    struct SettlementIntent {
        uint256 chainId;
        address target;
        bytes32 action;
        address shareToken;
        address cashToken;
        uint256 requestId;
        address holder;
        address recipient;
        uint256 shares;
        uint256 cashCents;
        uint256 valuationVersion;
        bytes32 evidenceHash;
        uint256 expiry;
        uint256 nonce;
        uint256 configVersion;
    }
    struct MaturityIntent {
        uint256 chainId;
        address target;
        bytes32 action;
        address shareToken;
        address cashToken;
        bytes32 claimId;
        uint256 principalCents;
        uint256 interestCents;
        bytes32 arrivalEvidenceHash;
        uint256 expiry;
        uint256 nonce;
        uint256 configVersion;
    }
    struct AbortIntent {
        uint256 chainId;
        address target;
        bytes32 action;
        address cashToken;
        address funder;
        uint256 cashCents;
        uint256 readyAt;
        uint256 expiry;
        uint256 nonce;
        uint256 configVersion;
    }

    HKRMBFundShare public immutable fundShare;
    MockRMBCash public immutable mockCash;
    address public immutable setupFunder;
    address public immutable investorA;
    address public immutable investorB;
    address public immutable valuationPublisher;
    address public immutable humanApprover;
    address public immutable gateSigner;
    address public immutable executor;
    address public immutable abortGuardian;

    Lifecycle public lifecycle;
    bool public requestsPaused;
    uint64 public openedAt;
    uint64 public abortReadyAt;
    uint256 public abortNonce;
    uint256 public cashBookCents;
    uint256 public overnightPrincipalCents;
    uint256 public termPrincipalCents;
    uint256 public accruedTermInterestCents;
    uint256 public lockedShares;
    uint256 public nextRequestId = 1;
    uint256 public maturityNonce;
    mapping(bytes32 => bool) public claimSettled;
    mapping(uint256 => RedemptionRequest) public redemptionRequests;
    Valuation public currentValuation;

    error InvalidConfiguration();
    error NotBound();
    error Unauthorized();
    error WrongLifecycle();
    error InvalidState();
    error InvalidValuation();
    error InvalidRequest();
    error InvalidIntent();
    error InvalidSignatures();
    error Expired();
    error InsufficientLiquidity();
    error PrematureMaturity();

    event Funded(address indexed originalFunder, uint256 cashCents);
    event Opened(uint64 at, uint256 totalShares);
    event RedemptionRequested(uint256 indexed id, address indexed holder, uint256 shares);
    event RedemptionCancelled(uint256 indexed id);
    event ValuationPublished(uint256 indexed version, uint64 indexed pricingDateUTC, uint256 navE8, bytes32 evidenceHash, bool revision);
    event RedemptionApproved(uint256 indexed id, bytes32 digest, uint256 cashCents, uint256 version, uint256 expiry);
    event ApprovalRevoked(uint256 indexed id);
    event RedemptionSettled(uint256 indexed id, address indexed recipient, uint256 shares, uint256 cashCents);
    event MaturityRecorded(bytes32 indexed claimId, uint256 principalCents, uint256 interestCents, bytes32 arrivalEvidenceHash);
    event RequestsPaused(bool paused);
    event AbortScheduled(uint256 readyAt);
    event PrelaunchAborted(address indexed originalFunder, uint256 cashCents);

    constructor(address shareToken, address cashToken, Roles memory r)
        EIP712("HKRMBRedemptionController", "1")
    {
        if (shareToken == address(0) || cashToken == address(0) || shareToken == cashToken ||
            shareToken.code.length == 0 || cashToken.code.length == 0 ||
            r.funder == address(0) || r.investorA == address(0) || r.investorB == address(0) ||
            r.valuationPublisher == address(0) || r.humanApprover == address(0) ||
            r.gateSigner == address(0) || r.executor == address(0) || r.abortGuardian == address(0) ||
            r.investorA == r.investorB || r.humanApprover == r.gateSigner ||
            r.humanApprover == r.executor || r.gateSigner == r.executor ||
            r.abortGuardian == r.funder) revert InvalidConfiguration();
        fundShare = HKRMBFundShare(shareToken);
        mockCash = MockRMBCash(cashToken);
        setupFunder = r.funder;
        investorA = r.investorA;
        investorB = r.investorB;
        valuationPublisher = r.valuationPublisher;
        humanApprover = r.humanApprover;
        gateSigner = r.gateSigner;
        executor = r.executor;
        abortGuardian = r.abortGuardian;
        if (fundShare.bindingExecutor() != r.executor || mockCash.bindingExecutor() != r.executor ||
            mockCash.setupFunder() != r.funder || fundShare.controller() != address(0) ||
            mockCash.controller() != address(0)) revert InvalidConfiguration();
    }

    function bindingsReady() public view returns (bool) {
        return fundShare.controller() == address(this) && mockCash.controller() == address(this);
    }

    function fundSetup() external nonReentrant {
        if (msg.sender != setupFunder) revert Unauthorized();
        if (lifecycle != Lifecycle.Unfunded || !bindingsReady()) revert NotBound();
        if (!mockCash.setupMinted() || mockCash.totalSupply() != INITIAL_CASH_CENTS ||
            fundShare.totalSupply() != 0 || fundShare.everIssued() ||
            mockCash.balanceOf(address(this)) != 0) revert InvalidState();
        lifecycle = Lifecycle.Funded;
        cashBookCents = INITIAL_CASH_CENTS;
        overnightPrincipalCents = INITIAL_OVERNIGHT_CENTS;
        termPrincipalCents = INITIAL_TERM_CENTS;
        mockCash.safeTransferFrom(setupFunder, address(this), INITIAL_CASH_CENTS);
        emit Funded(setupFunder, INITIAL_CASH_CENTS);
    }

    function open() external {
        if (msg.sender != executor) revert Unauthorized();
        if (lifecycle != Lifecycle.Funded || !bindingsReady() || fundShare.everIssued() ||
            fundShare.totalSupply() != 0 || mockCash.balanceOf(address(this)) < INITIAL_CASH_CENTS) revert InvalidState();
        lifecycle = Lifecycle.Open;
        openedAt = uint64(block.timestamp);
        fundShare.issue(investorA, INITIAL_A_SHARES);
        fundShare.issue(investorB, INITIAL_B_SHARES);
        emit Opened(openedAt, fundShare.totalSupply());
    }

    function netAssetsCents() public view returns (uint256) {
        return cashBookCents + overnightPrincipalCents + termPrincipalCents + accruedTermInterestCents;
    }

    function navFromBookE8() public view returns (uint256) {
        uint256 supply = fundShare.totalSupply();
        if (supply == 0) return 0;
        return netAssetsCents() * PAYMENT_DENOMINATOR / supply;
    }

    function publishValuation(uint64 pricingDateUTC, uint64 validUntil, uint256 accruedInterestCents, bytes32 evidenceHash) external {
        if (msg.sender != valuationPublisher) revert Unauthorized();
        if (lifecycle != Lifecycle.Open) revert WrongLifecycle();
        if (evidenceHash == bytes32(0) || pricingDateUTC % 1 days != 0 ||
            pricingDateUTC > block.timestamp || block.timestamp - pricingDateUTC > MAX_VALUATION_AGE ||
            validUntil <= block.timestamp || validUntil > pricingDateUTC + MAX_VALUATION_AGE ||
            pricingDateUTC < currentValuation.pricingDateUTC) revert InvalidValuation();
        if (termPrincipalCents == 0) {
            if (accruedInterestCents != 0) revert InvalidValuation();
        } else if (accruedInterestCents != 0 && accruedInterestCents != TERM_INTEREST_CENTS) {
            revert InvalidValuation();
        }
        bool revision = currentValuation.version != 0 && pricingDateUTC == currentValuation.pricingDateUTC;
        accruedTermInterestCents = accruedInterestCents;
        uint256 nextVersion = currentValuation.version + 1;
        uint256 nav = navFromBookE8();
        if (nav == 0) revert InvalidValuation();
        currentValuation = Valuation(pricingDateUTC, uint64(block.timestamp), validUntil, nextVersion, nav, evidenceHash, true);
        emit ValuationPublished(nextVersion, pricingDateUTC, nav, evidenceHash, revision);
    }

    function quoteCashCents(uint256 shares, uint256 navE8) public pure returns (uint256) {
        return shares * navE8 / PAYMENT_DENOMINATOR; // floor to RMB 0.01; residual remains with fund
    }

    function request(uint256 shares) external returns (uint256 id) {
        if (lifecycle != Lifecycle.Open || requestsPaused) revert WrongLifecycle();
        _requireCurrentValuation();
        if (shares == 0 || quoteCashCents(shares, currentValuation.navE8) == 0) revert InvalidRequest();
        id = nextRequestId++;
        redemptionRequests[id].holder = msg.sender;
        redemptionRequests[id].recipient = msg.sender;
        redemptionRequests[id].shares = shares;
        redemptionRequests[id].status = RequestStatus.Pending;
        lockedShares += shares;
        fundShare.lock(msg.sender, shares);
        emit RedemptionRequested(id, msg.sender, shares);
    }

    function cancel(uint256 id) external {
        RedemptionRequest storage r = redemptionRequests[id];
        if (r.status != RequestStatus.Pending || msg.sender != r.holder) revert InvalidRequest();
        r.status = RequestStatus.Cancelled;
        r.approvedDigest = bytes32(0);
        lockedShares -= r.shares;
        fundShare.release(r.holder, r.shares);
        emit RedemptionCancelled(id);
    }

    function hashSettlementIntent(SettlementIntent calldata intent) public view returns (bytes32) {
        return _hashTypedDataV4(keccak256(abi.encode(SETTLEMENT_TYPEHASH, intent)));
    }

    function approve(SettlementIntent calldata intent, bytes calldata humanSignature, bytes calldata gateSignature) external {
        _requireCurrentValuation();
        RedemptionRequest storage r = redemptionRequests[intent.requestId];
        if (r.status != RequestStatus.Pending) revert InvalidRequest();
        if (intent.chainId != block.chainid || intent.target != address(this) || intent.action != SETTLE_ACTION ||
            intent.shareToken != address(fundShare) || intent.cashToken != address(mockCash) ||
            intent.holder != r.holder || intent.recipient != r.recipient || intent.shares != r.shares ||
            intent.valuationVersion != currentValuation.version || intent.evidenceHash != currentValuation.evidenceHash ||
            intent.configVersion != CONFIG_VERSION || intent.nonce != r.nextNonce ||
            intent.cashCents != quoteCashCents(r.shares, currentValuation.navE8) || intent.cashCents == 0) revert InvalidIntent();
        if (intent.expiry <= block.timestamp || intent.expiry > currentValuation.validUntil) revert Expired();
        bytes32 digest = hashSettlementIntent(intent);
        _requireTwoSignatures(digest, humanSignature, gateSignature);
        r.nextNonce++;
        r.approvedDigest = digest;
        r.approvedCashCents = intent.cashCents;
        r.approvedVersion = intent.valuationVersion;
        r.approvalExpiry = intent.expiry;
        emit RedemptionApproved(intent.requestId, digest, intent.cashCents, intent.valuationVersion, intent.expiry);
    }

    function revoke(uint256 id) external {
        if (msg.sender != humanApprover) revert Unauthorized();
        RedemptionRequest storage r = redemptionRequests[id];
        if (r.status != RequestStatus.Pending || r.approvedDigest == bytes32(0)) revert InvalidRequest();
        r.approvedDigest = bytes32(0);
        r.nextNonce++;
        emit ApprovalRevoked(id);
    }

    function settle(uint256 id) external nonReentrant {
        if (msg.sender != executor) revert Unauthorized();
        _requireCurrentValuation();
        RedemptionRequest storage r = redemptionRequests[id];
        if (r.status != RequestStatus.Pending || r.approvedDigest == bytes32(0) ||
            r.approvedVersion != currentValuation.version || block.timestamp >= r.approvalExpiry ||
            r.approvedCashCents != quoteCashCents(r.shares, currentValuation.navE8)) revert InvalidIntent();
        uint256 amount = r.approvedCashCents;
        if (cashBookCents < amount || mockCash.balanceOf(address(this)) < amount) revert InsufficientLiquidity();
        r.status = RequestStatus.Settled;
        r.approvedDigest = bytes32(0);
        cashBookCents -= amount;
        lockedShares -= r.shares;
        mockCash.safeTransfer(r.recipient, amount);
        fundShare.burnEscrow(r.shares);
        emit RedemptionSettled(id, r.recipient, r.shares, amount);
    }

    function hashMaturityIntent(MaturityIntent calldata intent) public view returns (bytes32) {
        return _hashTypedDataV4(keccak256(abi.encode(MATURITY_TYPEHASH, intent)));
    }

    function recordMaturity(MaturityIntent calldata intent, bytes calldata humanSignature, bytes calldata gateSignature) external nonReentrant {
        if (msg.sender != executor) revert Unauthorized();
        if (lifecycle != Lifecycle.Open || !bindingsReady()) revert WrongLifecycle();
        bool term = intent.claimId == TERM_CLAIM;
        bool overnight = intent.claimId == OVERNIGHT_CLAIM;
        if ((!term && !overnight) || claimSettled[intent.claimId]) revert InvalidIntent();
        if (block.timestamp < openedAt + (term ? 7 days : 1 days)) revert PrematureMaturity();
        uint256 principal = term ? termPrincipalCents : overnightPrincipalCents;
        uint256 interest = term ? accruedTermInterestCents : 0;
        if (principal == 0 || (term && interest != TERM_INTEREST_CENTS) ||
            intent.chainId != block.chainid || intent.target != address(this) || intent.action != MATURITY_ACTION ||
            intent.shareToken != address(fundShare) || intent.cashToken != address(mockCash) ||
            intent.principalCents != principal || intent.interestCents != interest ||
            intent.arrivalEvidenceHash == bytes32(0) || intent.configVersion != CONFIG_VERSION ||
            intent.nonce != maturityNonce) revert InvalidIntent();
        if (intent.expiry <= block.timestamp) revert Expired();
        _requireTwoSignatures(hashMaturityIntent(intent), humanSignature, gateSignature);
        maturityNonce++;
        claimSettled[intent.claimId] = true;
        if (term) { termPrincipalCents = 0; accruedTermInterestCents = 0; }
        else { overnightPrincipalCents = 0; }
        cashBookCents += principal + interest;
        currentValuation.active = false; // require a fresh evidence version after asset mix changes
        mockCash.mintForMaturity(intent.claimId, principal + interest);
        emit MaturityRecorded(intent.claimId, principal, interest, intent.arrivalEvidenceHash);
    }

    function pauseRequests() external {
        if (msg.sender != executor) revert Unauthorized();
        requestsPaused = true;
        emit RequestsPaused(true);
    }

    function resumeRequests() external {
        if (msg.sender != executor) revert Unauthorized();
        requestsPaused = false;
        emit RequestsPaused(false);
    }

    function schedulePrelaunchAbort() external {
        if (msg.sender != setupFunder) revert Unauthorized();
        if (lifecycle != Lifecycle.Funded || fundShare.everIssued() || abortReadyAt != 0) revert InvalidState();
        abortReadyAt = uint64(block.timestamp + ABORT_DELAY);
        emit AbortScheduled(abortReadyAt);
    }

    function hashAbortIntent(AbortIntent calldata intent) public view returns (bytes32) {
        return _hashTypedDataV4(keccak256(abi.encode(ABORT_TYPEHASH, intent)));
    }

    function prelaunchAbort(AbortIntent calldata intent, bytes calldata guardianSignature) external nonReentrant {
        if (msg.sender != setupFunder) revert Unauthorized();
        if (lifecycle != Lifecycle.Funded || fundShare.everIssued() || abortReadyAt == 0 ||
            block.timestamp < abortReadyAt || fundShare.totalSupply() != 0) revert InvalidState();
        if (intent.chainId != block.chainid || intent.target != address(this) || intent.action != ABORT_ACTION ||
            intent.cashToken != address(mockCash) || intent.funder != setupFunder ||
            intent.cashCents != INITIAL_CASH_CENTS || intent.readyAt != abortReadyAt ||
            intent.nonce != abortNonce || intent.configVersion != CONFIG_VERSION) revert InvalidIntent();
        if (intent.expiry <= block.timestamp) revert Expired();
        if (ECDSA.recover(hashAbortIntent(intent), guardianSignature) != abortGuardian) revert InvalidSignatures();
        abortNonce++;
        lifecycle = Lifecycle.Aborted;
        cashBookCents = 0;
        overnightPrincipalCents = 0;
        termPrincipalCents = 0;
        mockCash.safeTransfer(setupFunder, INITIAL_CASH_CENTS);
        emit PrelaunchAborted(setupFunder, INITIAL_CASH_CENTS);
    }

    function _requireCurrentValuation() private view {
        if (lifecycle != Lifecycle.Open || !currentValuation.active ||
            block.timestamp >= currentValuation.validUntil) revert InvalidValuation();
    }

    function _requireTwoSignatures(bytes32 digest, bytes calldata humanSignature, bytes calldata gateSignature) private view {
        if (ECDSA.recover(digest, humanSignature) != humanApprover ||
            ECDSA.recover(digest, gateSignature) != gateSigner) revert InvalidSignatures();
    }
}
