// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;

import "@openzeppelin/contracts@5.0.2/token/ERC20/ERC20.sol";

interface IMockCashControllerBinding {
    function mockCash() external view returns (address);
    function bindingsReady() external view returns (bool);
}

/// @notice Academic test token only. No real RMB backing or commercial value.
/// @dev A maturity id is an additional replay guard. The Controller must bind it
///      to the unique underlying deposit claim and verify approved arrival evidence.
contract MockRMBCash is ERC20 {
    uint256 public constant INITIAL_CASH = 25_000 * 100;
    // Initial 25,000, overnight 20,000, term 55,000 and accrued interest 30.
    uint256 public constant MAX_TEST_SUPPLY = 100_030 * 100;

    address public immutable setupFunder;
    address public immutable bindingExecutor;
    address public controller;
    bool public setupMinted;
    mapping(bytes32 => bool) public usedMaturityRecord;

    error InvalidRole();
    error Unauthorized();
    error InvalidController();
    error AlreadyBound();
    error BindingsNotReady();
    error SetupAlreadyMinted();
    error SetupNotMinted();
    error InvalidMaturity();
    error DuplicateMaturity();
    error SupplyCapExceeded();

    event ControllerBound(address indexed controller);
    event SetupCashIssued(address indexed funder, uint256 amount);
    event MaturityCashIssued(bytes32 indexed recordId, uint256 amount);

    constructor(address funder, address executor)
        ERC20("Academic Mock RMB Cash", "MOCKRMB")
    {
        if (funder == address(0) || executor == address(0) || funder == executor) {
            revert InvalidRole();
        }
        setupFunder = funder;
        bindingExecutor = executor;
    }

    function decimals() public pure override returns (uint8) {
        return 2;
    }

    function bindController(address candidate) external {
        if (msg.sender != bindingExecutor) revert Unauthorized();
        if (controller != address(0)) revert AlreadyBound();
        if (candidate == address(0) || candidate == address(this) || candidate.code.length == 0) {
            revert InvalidController();
        }
        try IMockCashControllerBinding(candidate).mockCash() returns (address cashAddress) {
            if (cashAddress != address(this)) revert InvalidController();
        } catch {
            revert InvalidController();
        }
        controller = candidate;
        emit ControllerBound(candidate);
    }

    function mintSetup() external {
        if (msg.sender != setupFunder) revert Unauthorized();
        if (setupMinted) revert SetupAlreadyMinted();
        _requireReady();
        setupMinted = true;
        _mint(setupFunder, INITIAL_CASH);
        emit SetupCashIssued(setupFunder, INITIAL_CASH);
    }

    function mintForMaturity(bytes32 recordId, uint256 amount) external {
        if (msg.sender != controller) revert Unauthorized();
        if (!setupMinted) revert SetupNotMinted();
        _requireReady();
        if (recordId == bytes32(0) || amount == 0) revert InvalidMaturity();
        if (usedMaturityRecord[recordId]) revert DuplicateMaturity();
        if (amount > MAX_TEST_SUPPLY - totalSupply()) revert SupplyCapExceeded();
        usedMaturityRecord[recordId] = true;
        _mint(controller, amount);
        emit MaturityCashIssued(recordId, amount);
    }

    function _requireReady() private view {
        if (controller == address(0)) revert BindingsNotReady();
        try IMockCashControllerBinding(controller).bindingsReady() returns (bool ready) {
            if (!ready) revert BindingsNotReady();
        } catch {
            revert BindingsNotReady();
        }
    }
}
