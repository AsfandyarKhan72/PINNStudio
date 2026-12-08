from dataclasses import dataclass, field
from typing import List

# The recommended L-BFGS options -- what "Use recommended L-BFGS settings"
# applies, for every template and example: DeepXDE's own defaults
# (deepxde.optimizers.config). maxiter/maxfun only matter outside the
# Training Phases; with the box ticked, every L-BFGS run sets maxfun to 1.25
# times its own iterations, as DeepXDE does when maxfun is left unset.
LBFGS_RECOMMENDED = dict(maxcor=100, ftol=0.0, gtol=1e-8, maxiter=15000, maxfun=18750, maxls=50)


@dataclass
class PINNConfig:
    save_dir: str = ""

    adapt_method: str = "None"
    rar_cycles: int = 3
    rar_candidates: int = 50000
    rar_add_points: int = 500
    rar_adam_iters: int = 20000
    rar_lbfgs_iters: int = 10000
    # Stop refining early once the mean |residual| over the candidates is
    # below this (0 = off; rar_cycles is then a cap) -- DeepXDE's
    # Burgers-RAR example loops until it's below 0.005..
    rar_tolerance: float = 0.0
    # Which equation's residual to rank candidate points by when the PDE has
    # more than one governing equation (model.predict(x, operator=pde)
    # returns a list, one entry per equation, in the same order the
    # equations were entered in the PDE editor -- which lines up with
    # output order for every current template, one equation per output).
    # -1 (default) is the original, unchanged behavior: sum the absolute
    # residual across every equation. 0, 1, 2, ... restricts point
    # selection to that one equation/output's residual only.
    rar_output_selector: int = -1

    time_adaptive: bool = False
    ta_num_steps: int = 5
    ta_grid_size: int = 101

    ta_step_groups: str = ""
    ta_transfer_learning: bool = False
    ta_transfer_optimizer: str = "adam"
    # Sequential training on time windows with ONE network (needs transfer
    # learning, so each window starts from the previous one's weights):
    # - ta_growing: each window's residual and boundary points cover the whole
    #   time range so far [t_start, t1], with the true initial condition at
    #   t_start (Wight & Zhao 2021, "approach I").
    # - ta_backward: backward-compatible PINN (Mattey & Ghosh 2022): after each
    #   window the network's prediction on the time range so far is stored
    #   (ta_backward_points spatial points x ta_backward_times times per window)
    #   and later windows are held to it, with loss weight ta_backward_weight.
    # - ta_icgl_fraction: initial-condition guided learning (Mattey & Ghosh):
    #   before each window's training, fit the window's starting profile, held
    #   constant over the window, for this fraction of the first Adam phase's
    #   iterations (0 = off).
    # - ta_resample_rounds: adaptive resampling in each window (Wight & Zhao's
    #   approach I + resampling): after the window's training, ta_resample_points
    #   of ta_resample_candidates random points with the largest PDE residual are
    #   added to its collocation points and training continues for
    #   ta_resample_iters Adam iterations, ta_resample_rounds times (0 = off).
    ta_resample_rounds: int = 0
    ta_resample_points: int = 200
    ta_resample_candidates: int = 10000
    ta_resample_iters: int = 2000
    ta_growing: bool = False
    ta_backward: bool = False
    ta_backward_weight: float = 100.0
    ta_backward_times: int = 10
    ta_backward_points: int = 2000
    # Seed for choosing bc-PINN's stored points: -1 (default) follows the run's
    # seed setting; the benchmark configurations set 1234 explicitly (the value
    # their recorded runs used).
    ta_backward_seed: int = -1
    ta_icgl_fraction: float = 0.0

    parametric_study: bool = False
    parametric_param: str = "none"
    parametric_values: str = ""
    learning_rate: float = 0.001
    loss_type: str = "MSE"

    # Problem dimension
    problem_dim: str = "1D"  # "1D" or "2D"

    # PDE settings
    pde_expression: str = "du_t - 0.4 * du_xx"

    # Domain settings
    x_min: float = 0.0
    x_max: float = 1.0
    y_min: float = 0.0
    y_max: float = 1.0
    t_min: float = 0.0
    t_max: float = 1.0

    num_domain: int = 2000
    num_boundary: int = 200
    num_initial: int = 200
    num_test: int = 1000
    point_distribution: str = "Hammersley"
    # Extra training points ("anchors", DeepXDE's anchors=)
    # "none", "file" (a points file: one column per input, x[, y[, z]][, t])
    # or "box" (anchors_count random points; anchors_box gives a "lo,hi"
    # range per input column, ';'-separated, blank = that column's domain
    # range). Added to any measured-data points an inverse problem
    # already anchors.
    anchors_mode: str = "none"
    anchors_file: str = ""
    anchors_count: int = 1000
    anchors_box: str = ""

    plot_type: str = "Surface"
    # Split from a single shared "num_timesteps" field: the static "Line
    # (time steps)" plot and the GIF animations (Line/Surface Animation)
    # want different defaults -- fewer steps keeps the static overlay
    # readable, while more frames makes the animation play back slower/
    # smoother -- so each now has its own field instead of fighting over
    # one shared number (see also plot_linewidth / plot_linewidth_anim
    # below for the same split applied to line width).
    num_timesteps_line: int = 5
    num_timesteps_anim: int = 20

    # Initial condition
    ic_type: str = "sin"
    ic_expression: str = "np.sin(np.pi * x[:, 0:1])"

    # Boundary conditions (1D)
    bc_left: float = 0.0
    bc_right: float = 0.0
    bc_left_type: str = "Dirichlet"
    bc_right_type: str = "Dirichlet"

    # Neural network
    layers: List[int] = field(default_factory=lambda: [2, 64, 64, 64, 1])
    activation: str = "tanh"
    kernel_initializer: str = "Glorot uniform"

    # Network architecture: "FNN" (plain fully-connected, shared across all
    # outputs) or "PFNN" (parallel/independent sub-network per output,
    # merging only at the final layer -- DeepXDE's dde.nn.PFNN). layers[0]
    # (the raw input dimension) and layers[-1] (num_outputs) are unaffected;
    # only the hidden-layer entries change shape for PFNN (each becomes a
    # per-branch width repeated num_outputs times) -- computed where the
    # layer list is built (main_window.py._build_config()), never stored
    # here as anything other than the plain FNN-style flat list, to avoid
    # duplicating that shape logic across files. PFNN has no `regularization`
    # kwarg in DeepXDE, so weight_decay is silently not applied when this is
    # "PFNN" (codegen.py suppresses the regularization arg in that case).
    network_type: str = "FNN"
    # Multi-scale Fourier feature networks: network_type "MsFFN"
    # (all inputs) or "STMsFFN" (space and time separately); the scales sigma
    # of the random Fourier features, comma-separated.
    msffn_sigmas: str = "1, 10"
    msffn_sigmas_t: str = "1, 10"

    # Optional input/output transform: x_transformed = x_raw * scale + shift
    # (input, one entry per input dimension) and y_transformed = y_raw *
    # scale + shift (output, one entry per output component). Disabled by
    # default -- identity scale=1/shift=0 either way, so enabling with
    # untouched defaults changes nothing.
    input_transform_enabled: bool = False
    input_transform_scale: List[float] = field(default_factory=lambda: [1.0, 1.0])
    input_transform_shift: List[float] = field(default_factory=lambda: [0.0, 0.0])
    output_transform_enabled: bool = False
    output_transform_scale: List[float] = field(default_factory=lambda: [1.0])
    output_transform_shift: List[float] = field(default_factory=lambda: [0.0])
    # Formula mode -- DeepXDE's apply_feature_transform /
    # apply_output_transform with an arbitrary function, as its examples
    # use them: "scale" keeps the scale/shift rows above, "formula" uses:
    #   input_feature_formula   -- the network's input features, ';'-separated,
    #                              in the coordinates x, y, z, t
    #                              (e.g. "x*sin(y); x*cos(y)"); the first
    #                              layer is sized to the feature count;
    #   output_transform_formula -- one expression per output, '|'-separated,
    #                              in the coordinates and the raw network
    #                              outputs by name (a hard constraint, e.g.
    #                              "x*(1-x)*y*(1-y)*u"); blank = unchanged.
    input_transform_mode: str = "scale"
    input_feature_formula: str = ""
    output_transform_mode: str = "scale"
    output_transform_formula: str = ""

    # Training
    optimizer: str = "adam"
    iterations: int = 10000
    optimizer2: str = "none"
    iterations2: int = 5000
    loss_weights: List[float] = field(default_factory=lambda: [1.0, 1.0, 1.0, 1.0])
    loss_weight_obs: float = 1.0
    inv_param_log_scale: bool = False
    inv_param_save: str = "Every 100 iters"

    # Inverse PINN
    problem_type: str = "Forward"

    # Multi-output
    num_outputs: int = 1
    # Number of PDE residuals; 0 = one per output, as before.
    num_equations: int = 0
    output_names: str = "u"
    pde_expressions: str = "du_t - 0.4 * du_xx"
    # Named constants: JSON list of {"name", "value"}; each value a
    # number or an expression in math functions and earlier constants. Usable
    # by name in every expression of the problem (see core/constants.py).
    constants: str = ""

    # BCs left/right (all dims)
    bc_left_types: str = "Dirichlet"
    bc_right_types: str = "Dirichlet"
    bc_left_values: str = "0.0"
    bc_right_values: str = "0.0"
    bc_left_active: str = "True"
    bc_right_active: str = "True"
    bc_left_deriv: str = "False"
    bc_right_deriv: str = "False"

    # BCs bottom/top (2D only)
    bc_bottom_types: str = "Dirichlet"
    bc_top_types: str = "Dirichlet"
    bc_bottom_values: str = "0.0"
    bc_top_values: str = "0.0"
    bc_bottom_active: str = "True"
    bc_top_active: str = "True"
    bc_bottom_deriv: str = "False"
    bc_top_deriv: str = "False"

    # ICs
    ic_expressions: str = "np.sin(np.pi * x[:, 0])"
    ic_active: str = "True"
    # Exact (hard) initial conditions, one "True"/"False" per output like
    # ic_active: output = IC(x) + tau * network output, tau = (t - t_min) /
    # (t_max - t_min), so the condition holds exactly and needs no loss term
    # (its IC row is switched off). Built into the output transform by the
    # generators (codegen._exact_constraints).
    ic_hard: str = ""
    # Exact periodicity: every axis with a periodic boundary condition enters
    # the network as cos(2 pi x / L), sin(2 pi x / L) instead of x (L = the
    # domain's length on that axis), so the solution is periodic by
    # construction. Built into the input transform by the generators.
    periodic_inputs: bool = False
    # Harmonics for Exact periodicity (added in 1.7): "" (the default) keeps
    # the single pair cos(2 pi x / L), sin(2 pi x / L); a list such as
    # "1,2,4,8" gives cos/sin(2 pi k x / L) for each k on every periodic axis,
    # so fine periodic structure (phase-field microstructures, waves) does
    # not have to be built from the slowest mode alone. Needs periodic_inputs.
    periodic_input_harmonics: str = ""
    loss_weights_multi: str = ""
    # > 0 -> before training, each loss weight becomes
    # c / (that term's initial loss), as in DeepXDE's wave example
    # (loss_weights = 5 / initial_losses); the weights above are ignored.
    loss_weights_from_initial: float = 0.0
    # Gauss-Legendre points for integral(...) terms in the
    # equations (integro-differential ODEs) -- DeepXDE's quad_deg.
    integral_points: int = 20
    # Fractional equations -- frac(u) in an equation is DeepXDE's
    # discretized fractional operator applied to output u (1D: the sum of
    # the left and right Riemann-Liouville derivatives of order alpha; 2D/3D:
    # the integral over directions of the directional derivative, the
    # fractional Laplacian without its constant). alpha is a number, a
    # constant, or an inverse variable's name (trainable alpha);
    # resolution and meshtype as dde.data.FPDE's (e.g. "101" static in 1D,
    # "8, 100" dynamic in 2D: directions..., Grunwald-Letnikov points).
    fractional_alpha: str = "1.5"
    fractional_resolution: str = "100"
    fractional_meshtype: str = "dynamic"

    # Inverse settings
    inverse_param_name: str = "trainable_variable"
    inverse_param_init: float = 1.0
    inverse_data_file: str = ""
    inverse_ic_type: str = "expression"
    inverse_ic_file: str = ""
    forward_ic_from_file: bool = False
    forward_ic_file: str = ""
    # Exact initial condition from the IC file (added in 1.7): with output 1's
    # IC from a file and 'Exact' ticked, the file's values at t_min (a regular
    # grid over a periodic box, 1D or 2D) become a smooth Fourier interpolant
    # c0(x[, y]) and output 1 = c0 + tau * network, exact at t_min. Modes:
    # 0 (the default) keeps every Fourier mode of the grid (c0 passes through
    # the data); K > 0 keeps |n| <= K per axis (a smoothed IC for noisy data).
    ic_file_fourier_modes: int = 0
    # Also check the equation at the IC file's points (anchors). Off by
    # default: the file's points only enter the IC loss.
    ic_file_anchors: bool = False
    template_type: str = ""

    # Multiple trainable variables (Inverse). JSON-encoded list of
    # {"name": str, "init": float} dicts, one per trainable variable, in
    # order (variable 1 first). Empty string means "not set" -- fall back
    # to the single legacy inverse_param_name/inverse_param_init fields
    # above for configs saved before this feature existed. All trainable
    # variables are fit against the same shared measured-data setup below
    # (one or more files) -- variables never get their own private
    # dataset, no matter how many of them are being estimated.
    inverse_variables_json: str = ""
    # Which model output column the (legacy, single) measured-data file
    # corresponds to (0-based index into output_names). Defaults to
    # output 0. Superseded by inverse_obs_files_json below when that is
    # set; kept as the fallback for configs saved before multi-file
    # support existed.
    inverse_obs_output_idx: int = 0
    # Multiple measured-data files (Inverse). JSON-encoded list of
    # {"path": str, "output_idx": int, "weight": float} dicts, one per
    # measured-data file, in order (file 1 first) -- each file becomes
    # its own PointSetBC observation constraint and its own loss-weight
    # term. Empty string means "not set" -- fall back to a single entry
    # built from the legacy inverse_data_file/inverse_obs_output_idx/
    # loss_weight_obs fields above, so configs saved before this feature
    # existed keep loading as exactly one measured-data file, unchanged.
    inverse_obs_files_json: str = ""
    # Every measured point is also an anchor (the equation is checked
    # there too). Off keeps only the data loss -- much faster when the
    # measured data has many points.
    inverse_obs_anchors: bool = True
    # Use fewer of the measured points (the files stay as they are):
    # "all", "grid" (N points per space axis, evenly spaced, edges kept;
    # each time in a file reduced the same way) or "random" (N points,
    # with the run's seed). Applied to every measured-data file.
    inverse_obs_reduce: str = "all"
    inverse_obs_grid_n: int = 51
    inverse_obs_random_n: int = 1000

    # Export
    # Off by default -- solution data used to be written on every
    # non-Inverse run unconditionally; now it only happens when the user
    # opts in via the Export Solution Data dialog's checkbox.
    export_enabled: bool = False
    export_grid_size: int = 101
    export_t_steps: int = 11
    plot_output_idx: int = 0
    # Optional derived scalar field to plot in the Results panel instead of
    # a single raw output column -- e.g. "sqrt(u**2+v**2)" for the 1D
    # Schrodinger template's |h|, built from its two real-valued outputs
    # u (real part) and v (imaginary part). The expression's variables are
    # this problem's own output_names, so any future multi-output template
    # can define its own derived field the same way. Empty string (the
    # default) keeps the existing plot_output_idx-only behavior exactly as
    # it was -- this is purely additive.
    plot_custom_expr: str = ""
    # Display label for the field above (colorbar/axis label, and the
    # printed output name) -- falls back to the expression itself when left
    # blank. Ignored when plot_custom_expr is empty.
    plot_custom_label: str = ""
    # 1D "Surface" plot axis orientation (both the Standard and
    # Time-Adaptive final solution plots): True (the default) puts t on the
    # x-axis and the spatial domain x on the y-axis; False keeps the
    # original orientation (x on the x-axis, t on the y-axis). Only affects
    # the 1D x-t heatmap -- 2D/3D "Surface" plots show spatial snapshots at
    # fixed times and have no x/t axis choice to make. Defaulting to True
    # (rather than the pre-v32 False) is a deliberate, user-requested
    # change to what every 1D "Surface" plot looks like by default, not
    # just a new opt-in -- unlike plot_custom_expr above, which had to stay
    # inert-by-default for backward compatibility.
    plot_swap_xt: bool = True

    # Figure-size standardization for single-panel results plots (Loss,
    # Line, Surface, the two Animation GIF types, Parameter Convergence,
    # and their Time-Adaptive equivalents) -- deliberately NOT applied to
    # the multi-column Error Analysis comparison grids, which already pick
    # their own width from however many reference files/columns are being
    # compared and would look wrong forced into any of these modes, nor to
    # the Setup tab's domain-sampling preview plots, whose aspect ratio is
    # tied to the problem's own geometry. "Default" (the default) keeps
    # every in-scope figsize=(...) call exactly as it was before this
    # field existed -- fully backward compatible. "Square" forces a 1:1
    # aspect ratio (side length = the larger of that plot's own default
    # width/height). "Wide" keeps that plot's own default height but widens
    # it to a fixed 1.8x ratio -- useful for presentation slides. "Custom"
    # uses plot_figsize_w/plot_figsize_h for every in-scope plot regardless
    # of its own default dimensions.
    plot_figsize_mode: str = "Default"
    plot_figsize_w: float = 7.0
    plot_figsize_h: float = 5.0

    # L-BFGS
    lbfgs_use_default: bool = True
    lbfgs_maxcor: int = 100
    lbfgs_ftol: float = 0.0
    lbfgs_gtol: float = 1e-8
    float_type: str = "float32"
    lbfgs_maxiter: int = 15000
    lbfgs_maxfun: int = 18750
    lbfgs_maxls: int = 50
    lbfgs_float_type: str = "float32"
    ic_pretrain: bool = False
    ic_pretrain_optimizer: str = "adam"
    ic_pretrain_iterations: int = 20000
    ic_pretrain_num_test: int = 10000
    ic_pretrain_num_initial: int = 1000
    ic_pretrain_lr: float = 1e-3
    # Learning-rate decay for IC pre-training, same choices as a Training
    # Phase: "none", "step", "cosine", "exponential", "inverse time".
    ic_pretrain_decay_type: str = "none"
    ic_pretrain_decay_p1: float = 5000
    ic_pretrain_decay_p2: float = 0.9
    ic_pretrain_loss: str = "MSE"
    ic_pretrain_restore: bool = False
    ic_pretrain_restore_path: str = ""
    # Start from saved weights (added in 1.7): a .pt file saved by PINNStudio
    # or DeepXDE (a model checkpoint, or a bare state_dict) loaded into the
    # network right after the model is built, before training -- to continue
    # a run, or to start a related problem (the next time window, a changed
    # parameter) from a trained network. "" (the default) = random start, as
    # before. The network (layers, inputs, outputs, type) must match the file.
    init_weights_path: str = ""
    optimizer_scheduler: bool = False
    scheduler_phases: str = ""
    scheduler_same_weights: bool = True

    # Weight decay (L2 regularization on the network). Applies to
    # whichever network is being trained (main model, IC pre-training,
    # RAR refinement, every scheduler phase) since DeepXDE sets this at
    # the network level, not per optimizer call. 0.0 = off (default,
    # matches all pre-existing behavior). Not compatible with L-BFGS or
    # NNCG (DeepXDE raises an error if weight_decay > 0 for either) --
    # validated in the GUI before a run starts, not just left to crash.
    weight_decay: float = 0.0

    # Training Callbacks (all opt-in, off by default). Applied to the
    # live "Training Phases" scheduler (and the legacy single/dual-phase
    # fallback path) -- NOT to IC pre-training or the RAR refinement
    # sub-loop, which are short, purpose-built inner loops of their own
    # where early-stopping/point-resampling/checkpointing would fight
    # their intent rather than help it.
    cb_early_stopping: bool = False
    cb_early_stopping_min_delta: float = 0.0
    cb_early_stopping_patience: int = 2000
    cb_early_stopping_baseline: str = ""  # blank = None (no baseline)
    cb_early_stopping_monitor: str = "loss_train"  # or "loss_test"
    cb_early_stopping_start_from: int = 0  # needs deepxde>=1.12.0, guarded at codegen time

    cb_point_resampler: bool = False
    cb_point_resampler_period: int = 100
    cb_point_resampler_pde_points: bool = True
    cb_point_resampler_bc_points: bool = False

    cb_model_checkpoint: bool = False
    cb_checkpoint_period: int = 1000
    cb_checkpoint_save_better_only: bool = True
    cb_checkpoint_monitor: str = "train loss"  # or "test loss"

    cb_timer: bool = False
    cb_timer_minutes: float = 60.0

    # Training methods (adaptive training). Causal training (Wang, Sankaran
    # & Perdikaris, CMAME 2024) weights the PDE residual of each time chunk
    # by exp(-eps * sum of the earlier chunks' residual losses), so later
    # times count once earlier ones are solved. Per-point weights scale each
    # training point's residual by its own weight: "RBA" (residual-based
    # attention, Anagnostopoulos et al., CMAME 2024: lambda <- gamma*lambda
    # + eta*|r|/max|r|) or "SA-PINN" (self-adaptive weights, McClenny &
    # Braga-Neto, JCP 2023: lambda trained by gradient ascent, learning rate
    # sa_lr). During L-BFGS the causal weights are held; point weights are
    # dropped ("plain", the default) or held ("keep").
    causal_training: bool = False
    causal_chunks: int = 32
    causal_eps: float = 1.0
    # The paper's schedule (Algorithm 1): epsilon steps through 0.01, 0.1, 1,
    # 10, 100, moving on once every chunk weight is above 0.99. When on,
    # causal_eps is ignored. On by default: with a fixed eps = 1 the weights
    # on 1D Allen-Cahn stayed at ~0.98 (causal training barely acted).
    causal_anneal: bool = True
    point_weights: str = "None"        # "None", "RBA" or "SA-PINN"
    rba_gamma: float = 0.999
    rba_eta: float = 0.01
    sa_lr: float = 0.005
    # SA-PINN: rescale the weights to mean 1 after every ascent step (not in
    # the paper, whose weights only grow by ~sa_lr per Adam step). Off by
    # default: with the weights held during L-BFGS, as in the paper, the
    # original was the more reliable of the two (1D Allen-Cahn, three seeds,
    # 0.13-0.20% at t = 1 against 0.10-2.7% normalized).
    sa_normalize: bool = False
    # During L-BFGS: "plain" drops the point weights (L-BFGS refines on the
    # plain loss) or "keep" holds them at their last values. Kept weights
    # helped where the plain PINN struggles (1D Cahn-Hilliard, Allen-Cahn)
    # but made already-accurate problems (1D Burgers, Kovasznay) 2-10x worse.
    point_weights_lbfgs: str = "plain"

    # Training Monitors: optional, pure-observability DeepXDE
    # dde.callbacks.OperatorPredictor instances. Each one watches an
    # expression (built from plain output names and/or derivative names
    # using the exact same d{name}_x / d{name}_xx / d{name}_xy naming the
    # Custom PDE expression box already uses, via dde.grad.jacobian/
    # dde.grad.hessian -- the same calls _pde_standard() in codegen.py
    # already makes for the PDE residual itself) at a FIXED set of points,
    # logged every `period` iterations to its own file. This has zero
    # effect on training (no loss/gradient involvement, read-only) --
    # purely a diagnostic tap for things the loss curve can't show, e.g.
    # watching whether a derivative that should settle (like dfdc in a
    # split Cahn-Hilliard inverse problem) instead drifts while loss keeps
    # dropping, a signature of structural non-identifiability.
    training_monitors_enabled: bool = False
    # JSON-encoded list of dicts (plain json.dumps/json.loads -- the
    # convention sweep_parameters/geom_custom_shapes_json use, NOT the
    # repr()/ast.literal_eval convention ea_files uses):
    #   {"name": str,                 -- label; used in the log filename
    #                                     and as the plot legend prefix
    #    "points": [[x, y, ...], ...] -- fixed evaluation points, one
    #                                     inner list per point, each of
    #                                     length equal to this problem's
    #                                     raw input dimension (matches
    #                                     config.layers[0]: spatial dims
    #                                     plus a trailing time coordinate
    #                                     unless steady_state)
    #    "expr": str,                 -- comma-separated list of
    #                                     expressions, each a plain output
    #                                     name (e.g. "u") and/or a
    #                                     derivative name ("du_x",
    #                                     "du_xx", "du_xy", ...) exactly
    #                                     as the Custom PDE box accepts --
    #                                     evaluated together and logged as
    #                                     one multi-column row per
    #                                     checkpoint (OperatorPredictor's
    #                                     op can return a vector, not just
    #                                     a single value)
    #    "period": int}               -- epochs between checkpoints
    training_monitors: str = "[]"

    plot_colormap: str = "jet"
    # Multi-output problems: also save every output's own plot, as
    # solution_plot_<name>.<ext>, besides the selected "Plot output".
    plot_all_outputs: bool = True
    plot_levels: int = 100
    plot_resolution: int = 200
    plot_dpi: int = 300
    plot_n_2d_snapshots: int = 2
    plot_colorbar: bool = True
    plot_auto_range: bool = True
    plot_vmin: float = -1.0
    plot_vmax: float = 1.0
    plot_linewidth: float = 2.0
    # Line Animation (GIF)'s own line width -- kept separate from the
    # static plots' plot_linewidth above (see num_timesteps_line/_anim
    # comment) so the two can default differently.
    plot_linewidth_anim: float = 3.0
    plot_fps: int = 10

    # Font-size standardization: previously every plot across
    # the app hardcoded its own title/axis-label font sizes ad hoc, with
    # real inconsistencies even within the same plot type (e.g. Time-
    # Adaptive's own per-step suptitle was fontsize 11 in one branch and
    # 12 in another). These three settings now drive every multi-panel
    # comparison plot and single-panel plot across Standard/RAR/TA/Error
    # Analysis/Parametric Sweep, in both generate_script() and
    # generate_clean_script(), plus all three Restore & Visualize script
    # builders. plot_title_fontsize is the figure-level suptitle (e.g.
    # "Step 1: t = 0.00 -> 0.25 -- PINN vs Reference"); plot_subplot_title_
    # fontsize is each individual panel's own title (e.g. "PINN", "Reference",
    # "Error (L2 rel = ...)"); plot_axis_label_fontsize covers x/y axis
    # label text and tick labels. Defaults match each role's own dominant
    # existing value app-wide (13 for the figure-suptitle convention
    # already used by the Error Analysis/Loss Plot title text; 10 for the
    # overwhelming majority of per-panel .set_title(..., fontsize=10)
    # calls; 10 for axis labels, matching matplotlib's own un-set
    # default, since no call site passed an explicit axis-label fontsize
    # before this existed); a few minor, previously-inconsistent outlier
    # call sites (e.g. a couple of stray fontsize=11/12 suptitles)
    # intentionally converge onto these single defaults rather than
    # preserving every prior ad hoc value, same precedent as an earlier
    # plot_resolution unification.
    plot_title_fontsize: float = 13.0
    plot_subplot_title_fontsize: float = 10.0
    plot_axis_label_fontsize: float = 10.0
    # Parameter convergence plot and animation (inverse problems; Plot
    # settings -> Line / Animation): the same style in Solve, the exported
    # script and Restore. Log scale is inv_param_log_scale. Defaults are
    # codegen.PARAM_STYLE_DEFAULTS.
    param_plot_color: str = "#e03131"
    param_plot_linewidth: float = 3.0
    param_plot_markers: bool = False
    param_plot_show_true: bool = True
    param_true_color: str = "#212529"
    param_true_style: str = "--"
    param_plot_show_final: bool = True
    param_final_color: str = "#868e96"
    param_final_style: str = ":"
    param_anim_color: str = "#e03131"
    param_anim_linewidth: float = 3.0
    param_anim_frames: int = 60
    # "combined": one figure with a panel per parameter; "separate": also one
    # figure per parameter (<name>_convergence_plot.png / _animation.gif)
    param_plot_figures: str = "combined"
    param_anim_figures: str = "combined"
    # How the curve is drawn: "line", "line_markers" or "markers" (dots
    # only), the marker's shape and size; the animation can also mark the
    # current value with a dot at the curve's tip. param_plot_markers above
    # is the older on/off for markers, still read from saved problems.
    param_plot_draw: str = "line"
    param_plot_marker: str = "o"
    param_plot_marker_size: float = 4.0
    param_anim_draw: str = "line"
    param_anim_head: bool = True
    # Grid lines on every line-type figure (line plots and animations, line
    # comparisons, loss, parameter convergence); Plot settings -> General.
    plot_grid: bool = True
    # The reference in line comparisons (Error Analysis): "line" or "dots".
    plot_ref_style: str = "line"
    # Numbers written in figures (Plot settings -> General -> Numbers):
    # significant digits (parameter values get two more), and scientific
    # notation "auto" (below 0.01 or from 100,000 up), "always" or "never",
    # written as "1.2 x 10^-4" ("times") or "1.2e-04" ("e").
    plot_sig_digits: int = 4
    # Line colours of the PINN and the reference in every line figure, the
    # |Error| panels' colormap ("" = the solution's), how many panels a row
    # of an Error Analysis grid has, and the animations' resolution.
    plot_pinn_color: str = "#ff6b6b"
    plot_ref_color: str = "#4dabf7"
    plot_err_colormap: str = ""
    plot_ea_cols: int = 4
    plot_dpi_anim: int = 150
    # Legend font size (0 = each figure's own, 7-10) and the grid of the 3D
    # surfaces (faces get slow to draw above about 40 points per side).
    plot_legend_fontsize: float = 0.0
    plot_resolution_3d: int = 40
    # The level of the surface drawn in Error Analysis' 3D view of a 3D box
    # problem ("" = the middle of the reference's range, e.g. 0 for a phase
    # field between -1 and 1).
    plot_iso_level: str = ""
    plot_sci_notation: str = "auto"
    plot_sci_style: str = "times"

    # Loss Plot Settings: previously every loss plot across the
    # app hardcoded "semilogy of summed Train/Test loss" with no user
    # control, and model.train()'s own display_every -- which doubles as
    # the loss plot's own sampling granularity, since DeepXDE's
    # LossHistory only ever records a row every display_every steps --
    # was scattered across ~20 call sites at different hardcoded values
    # (1000 for Adam-like phases, 200 for L-BFGS-like phases, 500 for RAR's
    # own Adam rounds). loss_plot_mode: "train_test" (default, unchanged
    # behavior) plots only the summed Train/Test totals; "individual"
    # plots each individual loss TERM's train value as its own line (PDE
    # terms labeled by output name, e.g. "PDE (u)"; every other term --
    # boundary/initial conditions -- labeled generically as "Constraint N"
    # since codegen's own BC/IC term list is built from runtime JSON, not
    # statically enumerable at codegen time without duplicating that
    # logic and risking a label/term mismatch) -- DeepXDE tracks Test loss
    # only as a single summed total, never per-term, so "individual" has
    # no per-term Test lines; "all" plots both the Train/Test totals AND
    # every individual Train term together. loss_display_every: a single
    # value applied to every model.train() call that feeds the plotted
    # loss curve (confirmed with the user: one shared value, not kept
    # split by phase) -- replaces the old scattered 1000/200/500
    # constants; does NOT touch the few display_every call sites that are
    # unrelated short pretraining phases whose own loss_history is
    # discarded, never plotted (IC pretraining's display_every=10000).
    # loss_plot_log_y: True (default) matches the always-semilogy behavior
    # every loss plot in the app has always had.
    loss_plot_mode: str = "train_test"
    loss_display_every: int = 1000
    loss_plot_linewidth: float = 2.0
    loss_plot_log_y: bool = True

    # Line (time steps) and Line Animation (GIF) plot a 1D curve of u vs x
    # only -- for a 2D/3D problem that leaves y (and z, in 3D) unaccounted
    # for. Every such line-type plot across the whole app (live Solve,
    # Export as DeepXDE Script, Restore & Visualize, both plain and
    # Time-Adaptive, and all three Error Analysis line-comparison
    # implementations) now reads its y/z slice from here instead of each
    # silently hardcoding the domain midpoint on its own. _auto=True (the
    # default, matching the previous hardcoded behavior exactly) means
    # "use (y_min+y_max)/2 / (z_min+z_max)/2 at codegen time"; _auto=False
    # uses the paired float value the user typed in. Same
    # auto-flag-plus-manual-value shape as plot_auto_range/plot_vmin/
    # plot_vmax just above, for the same reason. Deliberately not
    # range-validated against y_min/y_max (or z_min/z_max) in validate()
    # below -- same "not exhaustive" philosophy already applied to
    # geom_radius/geom_center_x etc.; an out-of-domain slice just
    # extrapolates rather than being rejected.
    line_slice_y_auto: bool = True
    line_slice_y: float = 0.0
    line_slice_z_auto: bool = True
    line_slice_z: float = 0.0

    # Optional title/axis-label overrides for the plot built from the
    # Setup tab's "Plot output" settings (live Solve, "Export as DeepXDE
    # Script"). Empty string means "keep the auto-generated default" --
    # same blank-means-default convention Restore & Visualize's own
    # title/xlabel/ylabel fields already use.
    plot_title_override: str = ""
    plot_xlabel_override: str = ""
    plot_ylabel_override: str = ""

    ea_files: str = "[]"
    ea_do_line: bool = True
    ea_do_surface: bool = True

    # Error Metrics to Compute: previously the Error Analysis
    # dialog's "L2 Relative"/"MSE"/"Max Error" checkboxes were pure dead
    # UI -- their state was stored but nothing downstream ever read it,
    # so every metric was always computed and shown regardless of what
    # was checked, and different plots/log lines showed different
    # subsets (RAR's log line showed L2+MSE, its plot panel showed Max,
    # Time-Adaptive showed Max in one branch and RMSE in another, the 1D
    # standalone Error Analysis surface plot showed no metric value at
    # all). These three fields now actually gate what gets computed and
    # displayed, consistently, everywhere a comparison plot or log line
    # shows an error metric. Default changed to ONLY L2 relative error
    # enabled (previously all three were checked by default in the
    # dialog, even though none of them did anything) -- a real behavior
    # change, matching what the user asked for.
    ea_metric_l2: bool = True
    ea_metric_mse: bool = False
    ea_metric_max: bool = False
    # Reference solution from a formula instead of files:
    # ea_ref_mode "files" | "formula"; ea_ref_formula has one expression
    # per output ('|'-separated, blank = no reference for that output) in
    # x, y, z, t with numpy math names plus erf/norm_cdf; ea_ref_times are
    # the comparison times (comma-separated; blank = 5 evenly spaced over
    # [t_min, t_max]; ignored when steady); ea_ref_grid is the points per
    # axis of the reference grid (0 = 201 in 1D, 101 in 2D, 31 in 3D).
    # The generated scripts write these as ordinary reference files, so
    # Error Analysis itself is unchanged.
    ea_ref_mode: str = "files"
    ea_ref_formula: str = ""
    ea_ref_times: str = ""
    ea_ref_grid: int = 0

    # Geometry type & 3D domain
    geometry_type: str = "Rectangle"  # 2D: Rectangle|Disk|Ellipse|Triangle|Polygon|Custom ; 3D: Cuboid|Sphere
    z_min: float = 0.0
    z_max: float = 1.0

    # Custom geometry (2D only, Phase 1): an ORDERED list of primitive
    # shapes combined with boolean operations -- a small COMSOL-style CSG
    # sequence, mirroring DeepXDE's own CSGUnion/CSGDifference/
    # CSGIntersection, which this is built directly on top of (no new
    # geometry math of our own). JSON-encoded list of dicts, one per shape,
    # in build order:
    #   {"type": "Rectangle"|"Disk"|"Ellipse"|"Triangle"|"Polygon",
    #    "op": "base"|"union"|"subtract"|"intersect", <shape's own params>}
    # The first shape's "op" is always ignored (it's the starting region);
    # each later shape's "op" combines it against the RUNNING result built
    # so far from every earlier shape -- same order-matters sequential-tree
    # semantics as COMSOL's own Boolean Operations, not a flat set.
    # Per-type params (same fields/format the single-shape geom_* widgets
    # above already use, just scoped to one entry in this list instead of
    # being the problem's only shape):
    #   Rectangle: x_min, x_max, y_min, y_max
    #   Disk:      center_x, center_y, radius
    #   Ellipse:   center_x, center_y, semi_major, semi_minor, angle
    #   Triangle:  vertices ("x1,y1;x2,y2;x3,y3")
    #   Polygon:   vertices ("x1,y1;x2,y2;...", 4+ points)
    # Only read/written when geometry_type == "Custom"; empty/"[]" otherwise.
    geom_custom_shapes_json: str = "[]"
    # True when the Custom geometry was drawn on the Sketch canvas (Domain ->
    # Shape -> Sketch). Only decides which editor the GUI reopens it in;
    # geometry_type stays "Custom" and the shapes above are what trains.
    geom_sketch: bool = False

    # Disk / Ellipse / Sphere center
    geom_center_x: float = 0.5
    geom_center_y: float = 0.5
    geom_center_z: float = 0.5
    geom_radius: float = 0.5

    # Ellipse
    geom_semi_major: float = 0.5
    geom_semi_minor: float = 0.3
    geom_angle: float = 0.0

    # Triangle / Polygon vertices, "x1,y1;x2,y2;..." format
    geom_triangle_vertices: str = "0,0;1,0;0,1"
    geom_polygon_vertices: str = "0,0;1,0;1,0.6;0.5,1;0,0.6"

    # Shape-aware boundary conditions for non-box geometries (JSON-encoded)
    bc_boundary_json: str = ""  # Disk/Ellipse/Sphere: one BC group per output
    bc_edge_json: str = ""      # Triangle/Polygon: one BC group per edge per output

    # Fully-customizable BC builder, used when no Quick Example template is
    # selected -- a flat, user-authored list of BCs (any DeepXDE BC class,
    # any location, any output), independent of geometry_type. JSON-encoded
    # list of dicts; see MainWindow._build_custom_bc_json().
    custom_bc_json: str = ""

    # Steady-state (time-independent) problems, e.g. the Poisson equation.
    # When True, the generated script builds a plain dde.data.PDE over the
    # spatial geometry only -- no GeometryXTime, no time axis on the
    # network input, no Initial Condition, no Time Adaptive Training
    # (inherently time-stepped). x_min/x_max/y_min/y_max/z_min/z_max still
    # define the spatial domain as usual; t_min/t_max/num_initial/
    # ic_expressions/time_adaptive are all ignored. adapt_method is NOT
    # ignored -- Residual-based Adaptive Refinement (RAR, adapt_method ==
    # "RAR") has no dependency on a time axis (it just resamples
    # collocation points toward the largest current PDE residual) and
    # remains fully usable for a steady-state problem; see codegen.py's
    # RAR loop and per-round diagnostics for the _is_steady-aware code
    # paths this takes.
    steady_state: bool = False

    # GPU device selection & memory reservation for the generated training
    # script. device_index picks which CUDA device to train on (0 = first
    # GPU, matching all prior behavior -- unchanged default); memory_fraction
    # is the maximum share of that device's memory PyTorch is allowed to
    # reserve upfront (0.95 = the prior hardcoded default, also unchanged).
    # Both are ignored when no CUDA device is available -- the generated
    # script always falls back to CPU in that case regardless of these.
    gpu_device_index: int = 0
    gpu_memory_fraction: float = 0.95
    # Where to train: "auto" = the GPU when there is one (the default),
    # "cpu" = always the CPU. A small network often trains faster on the CPU,
    # where each step does not wait for the GPU (see the README's timing
    # section).
    train_device: str = "auto"
    # CPU threads for CPU training: 0 = Automatic (about one per performance
    # core, at most 8), or a number of your own.
    cpu_threads: int = 0

    # Reproducibility. When on (the default), the generated script calls
    # dde.config.set_random_seed(random_seed) once, right at the start --
    # this seeds NumPy, PyTorch and Python's own `random` together (that's
    # what DeepXDE's helper does internally), so point sampling and network
    # weight initialization are the same every run. Deliberately NOT paired
    # with torch.backends.cudnn.deterministic=True -- that would make GPU
    # runs bit-for-bit reproducible too, but costs real training speed, and
    # speed was judged more valuable than that last mile of exactness here.
    # 2026 is just a fixed, memorable default -- there's nothing special
    # about the number itself.
    use_random_seed: bool = True
    random_seed: int = 2026

    # Parameter Sweep. Distinct from the older parametric_study/
    # parametric_param/parametric_values fields above: those predate the
    # Optimizer Scheduler and multi-output loss-weights system, and their
    # own code comment in codegen.py already documents that 4 of their 6
    # options are dead (silently do nothing) as a result -- they're left
    # in place rather than removed here to avoid breaking existing script
    # generation, but nothing new should build on them. This sweep system
    # is driven from the GUI/a dedicated sweep runner repeatedly calling
    # the normal, already-correct single-run codegen path (see
    # pinnstudio/core/sweep_registry.py), not from an internal loop
    # inside the generated script, so it has no equivalent dependency on
    # a particular training architecture to go stale over.
    sweep_enabled: bool = False
    # "oat" (one-at-a-time, every other swept field held at its baseline
    # value), "grid" (every combination of every parameter's values --
    # COMSOL calls this "All combinations"), or "zip" (every swept
    # parameter's Nth value run together as one combination -- COMSOL's
    # "Specified combinations"; every parameter must have the same
    # number of values, checked in validate() below).
    sweep_mode: str = "oat"
    # Sweep_mode "bayes" -- Bayesian search (DeepXDE's
    # Helmholtz HPO example): the baseline, then sweep_bayes_calls - 1
    # runs each chosen by a Gaussian-process model of the results so far
    # (pinnstudio/core/bayes_opt.py), minimizing the final training loss
    # ("loss") or the Error Analysis L2 error ("l2"). Each swept parameter
    # is a search range: min..max (linear or log scale), or its list of
    # values as the choices. The first sweep_bayes_initial runs are the
    # starting runs: a baseline inside the search space counts as one of them,
    # the others are random.
    sweep_bayes_calls: int = 20
    sweep_bayes_initial: int = 5
    sweep_bayes_objective: str = "loss"
    sweep_bayes_seed: int = 0
    # JSON-encoded list of swept parameters, one dict per added row:
    #   {"id": "<sweep_registry id>", "mode": "list", "values": [..]}
    #   {"id": "...", "mode": "linear"|"log", "min": .., "max": .., "n": ..}
    # "id" is a key into sweep_registry.available_params()'s ids for this
    # config. Empty list ("[]", the default) means no sweep configured.
    sweep_parameters: str = "[]"

    # Where a sweep organizes its own output -- distinct from save_dir
    # above (which is whatever the Setup tab's own "Save results to" is
    # set to, and would make every run in a sweep collide into the same
    # folder if reused as-is). Blank -- the default, since this is a new
    # field a hand-edited/old save file won't have -- falls back to
    # sweep_runner.sweep_root_dir()'s own default location. Every run
    # (baseline included) gets its own descriptively-named subfolder
    # under <sweep_save_dir>/<sweep_label>_sweep__<timestamp>/ -- see sweep_runner.py.
    sweep_save_dir: str = ""
    # Also run the current settings unchanged (the "baseline") before the
    # swept values: "on", "off", or "auto" (the default) -- on only where
    # it is a needed reference point, One-at-a-time with 2+ parameters
    # and Bayesian search (sweep_runner.includes_baseline). The GUI's
    # checkbox shows the resolved value and stores "on"/"off" once the
    # user clicks it.
    sweep_include_baseline: str = "auto"
    # Name part of the sweep's folder, "<sweep_label>_sweep__<timestamp>"
    # (set by the GUI from the loaded example / problem, like a normal
    # run's "<label>__<timestamp>" folder). Blank -> "sweep__<timestamp>".
    sweep_label: str = ""
    # What each run in a sweep actually saves (model, loss/solution
    # plot, Error Analysis figures if configured) is controlled by the
    # same plot_type/plot_output_idx/plot_custom_expr/plot_custom_label/
    # export_t_steps fields a normal Solve already uses -- "same_as_setup"
    # (the default, i.e. exactly today's behavior) leaves those alone.
    # "custom" overrides them for every run in the sweep (baseline
    # included) with the sweep_plot_* fields below, without touching
    # what the Setup tab itself shows/uses for a normal Solve.
    sweep_export_mode: str = "same_as_setup"
    sweep_plot_type: str = "Surface"
    sweep_plot_output_idx: int = 0
    sweep_plot_custom_expr: str = ""
    sweep_plot_custom_label: str = ""
    sweep_export_t_steps: int = 11

    def validate(self):
        """Sanity-check the fields that would otherwise either silently
        produce a degenerate run or crash deep inside DeepXDE/PyTorch with a
        traceback that gives no hint it was a config problem -- most
        importantly the ones a hand-edited or corrupted .pinn.json save
        file could set to something the GUI's own spinboxes/combo boxes
        would never allow (a negative iteration count, an empty layers
        list, an inverted domain range, etc.). Returns a list of
        human-readable problem descriptions; an empty list means the config
        is safe to hand to codegen. Deliberately not exhaustive -- this
        catches the failure modes that are easy to hit from a hand-edited
        file and hard to diagnose from the resulting crash, not every
        possible misconfiguration."""
        errors = []
        import json as _json_bc
        try:
            _bc_rows = _json_bc.loads(self.custom_bc_json) if (self.custom_bc_json or "").strip() else []
        except (ValueError, TypeError):
            _bc_rows = []
        for _i, _r in enumerate(_bc_rows if isinstance(_bc_rows, list) else []):
            if isinstance(_r, dict) and str(_r.get("location", "")).strip() == "False":
                errors.append(f"BC {_i + 1} picks no part of the boundary (its last edge was taken out): pick its "
                              f"edges in the Geometry view, or delete the BC.")
            if isinstance(_r, dict):
                try:
                    _comp = int(_r.get("component", 0) or 0)
                except (TypeError, ValueError):
                    _comp = 0
                if not 0 <= _comp < int(self.num_outputs or 1):
                    errors.append(f"BC {_i + 1} applies to output {_comp + 1}, but the problem has "
                                  f"{int(self.num_outputs or 1)} output(s): pick one of them in the BC's Output box.")
        if self.causal_training:
            if self.steady_state:
                errors.append("Causal training needs a time-dependent problem (it weights the residual by time).")
            elif self.problem_dim == "ODE":
                errors.append("Causal training isn't available for an ODE (PINNStudio solves it as a problem in t "
                              "without a separate time axis); turn it off.")
            if int(self.causal_chunks) < 2:
                errors.append("Causal training: the number of time chunks must be at least 2.")
            if float(self.causal_eps) <= 0:
                errors.append("Causal training: the causality parameter epsilon must be positive.")
        if self.time_adaptive and self.problem_dim == "ODE":
            errors.append("Time-adaptive training isn't available for an ODE (PINNStudio solves it as a problem in t "
                          "without a separate time axis, so there are no time windows to step through); switch it off.")
        elif self.time_adaptive and self.steady_state:
            errors.append("Time-adaptive training needs a time-dependent problem; switch it off for a stationary one.")
        if self.time_adaptive and str(getattr(self, "problem_type", "Forward")) == "Inverse":
            errors.append("Time-adaptive training is available for forward problems only (the window removes it in "
                          "Inverse mode): switch time-adaptive training off, or solve the forward problem.")
        if self.time_adaptive and (self.ta_growing or self.ta_backward):
            _which = " and ".join(n for n, on in (("Growing time range", self.ta_growing),
                                                  ("Backward compatibility", self.ta_backward)) if on)
            if not self.ta_transfer_learning:
                errors.append(f"Time-adaptive training: {_which} train one network through all the time windows, "
                              "so they need 'transfer learning' (each window starts from the previous one's "
                              "weights) -- tick it, or untick " + _which + ".")
            if self.ta_backward and (int(self.ta_backward_times) < 1 or int(self.ta_backward_points) < 1):
                errors.append("Time-adaptive training: backward compatibility needs at least 1 time per window "
                              "and 1 point.")
        if self.time_adaptive and int(self.ta_resample_rounds) > 0 and (
                int(self.ta_resample_points) < 1 or int(self.ta_resample_candidates) < int(self.ta_resample_points)
                or int(self.ta_resample_iters) < 1):
            errors.append("Time-adaptive training: resampling needs at least 1 point per round, at least as many "
                          "candidates as points, and at least 1 Adam iteration per round.")
        if self.time_adaptive and int(self.ta_resample_rounds) > 0 and self.point_weights not in ("None", "", None):
            errors.append("Time-adaptive training: resampling adds collocation points, which per-point weights "
                          f"({self.point_weights}) can't follow -- set Per-point weights to None, or resampling "
                          "rounds to 0.")
        if self.point_weights not in ("None", "", None):
            # per-point weights belong to fixed training points; a point resampler moves
            # the points every few steps and the weights would start over each time
            _batched = False
            try:
                import json as _json_pw
                for _e in _json_pw.loads(self.custom_bc_json or "[]") or []:
                    if (isinstance(_e, dict) and _e.get("type") in ("pointset", "pointset_operator")
                            and int(_e.get("batch_size", 0) or 0) > 0):
                        _batched = True
            except (ValueError, TypeError):
                pass
            if self.cb_point_resampler and (self.cb_point_resampler_pde_points or self.cb_point_resampler_bc_points):
                errors.append(f"Per-point weights ({self.point_weights}) belong to fixed training points, but the "
                              "Point Resampler callback replaces the points every "
                              f"{int(self.cb_point_resampler_period)} steps and the weights would start over each "
                              "time -- turn the Point Resampler off, or set Per-point weights to None.")
            elif _batched:
                errors.append(f"Per-point weights ({self.point_weights}) belong to fixed training points, but a "
                              "Point Set condition with a batch size resamples the points every 100 steps (as in "
                              "DeepXDE) and the weights would start over each time -- set its batch size to 0, or "
                              "Per-point weights to None.")
        if self.time_adaptive and not 0 <= float(self.ta_icgl_fraction) < 1:
            errors.append("Time-adaptive training: the initial-condition guided learning fraction must be "
                          "from 0 (off) to below 1.")
        _hard = [h.strip() == "True" for h in (self.ic_hard or "").split(",")]
        if self.ic_pretrain and not self.steady_state and self.problem_dim != "ODE" and not self.forward_ic_from_file:
            _act = [h.strip() == "True" for h in (self.ic_active or "").split(",")]
            if not any(_act[:int(self.num_outputs)]):
                errors.append("IC pre-training fits the network to the initial conditions given as loss terms, "
                              "but no output has one (an exact initial condition needs no pre-training) -- "
                              "untick IC pre-training.")
        # Loss functions: the residual targets are 0, so a relative or percentage
        # loss divides by zero (infinite loss); softplus is not a DeepXDE loss
        # with PyTorch. The window offers MSE and MAE; an older saved problem may
        # still name one of the others.
        import json as _json_lf
        _bad_loss = set()
        for _lf in [self.loss_type, getattr(self, "ic_pretrain_loss", "MSE")] + [
                (_p or {}).get("loss", "MSE") for _p in (_json_lf.loads(self.scheduler_phases or "[]")
                                                         if self.optimizer_scheduler else [])
                if isinstance(_p, dict)]:
            if str(_lf) not in ("MSE", "MAE", "mean squared error", "mean absolute error"):
                _bad_loss.add(str(_lf))
        if _bad_loss:
            errors.append(f"Loss function {', '.join(sorted(_bad_loss))}: not usable for a PINN (the equation residuals "
                          f"have target 0, or the loss does not exist with PyTorch) -- choose MSE or MAE in the "
                          f"Training phases.")
        if self.ic_pretrain and (self.steady_state or self.problem_dim == "ODE"):
            errors.append("IC pre-training needs a time-dependent PDE: "
                          + ("an ODE's initial values are conditions at t0, not initial-condition loss terms"
                             if self.problem_dim == "ODE" else "a steady problem has no initial condition")
                          + " -- untick IC pre-training.")
        if self.ic_pretrain and self.ic_pretrain_restore:
            import os as _os_icr
            _rp = (self.ic_pretrain_restore_path or "").strip()
            if not _rp:
                errors.append("IC pre-training: 'Restore' is chosen but no saved pre-training model is given -- "
                              "browse to the .pt file, or choose to pre-train.")
            elif not _os_icr.path.isfile(_rp):
                errors.append(f"IC pre-training: the saved pre-training model {_rp!r} does not exist -- check the "
                              f"path, or choose to pre-train.")
        _iwp = (getattr(self, "init_weights_path", "") or "").strip()
        if _iwp:
            import os as _os_iw
            if not _os_iw.path.isfile(_iwp):
                errors.append(f"Start from saved weights: the file {_iwp!r} does not exist -- check the path, or "
                              f"clear the field to start from random weights.")
            if self.time_adaptive and not self.steady_state:
                errors.append("Start from saved weights is not used with Time-Adaptive training (each step builds "
                              "its own network) -- use its transfer learning, or clear the field.")
            if self.ic_pretrain:
                errors.append("Start from saved weights and IC pre-training both set the starting network -- "
                              "use one of them.")
        if any(_hard):
            _ics = (self.ic_expressions or "").split("|")
            if self.steady_state or self.problem_dim == "ODE":
                errors.append("Exact initial condition: needs a time-dependent PDE problem.")
            if self.time_adaptive:
                errors.append("Exact initial condition can't be combined with time-adaptive training yet "
                              "(each time step starts from the previous step's solution, not the formula) -- "
                              "untick 'Exact' on the Initial Conditions page, or switch time-adaptive training off.")
            _file0 = bool(getattr(self, "forward_ic_from_file", False))
            if _file0 and _hard and _hard[0]:
                _per_ax = _periodic_axes(self)
                _need = ["x"] + (["y"] if self.problem_dim == "2D" else [])
                if self.problem_dim not in ("1D", "2D"):
                    errors.append("Exact initial condition from a file: 1D and 2D problems only -- untick 'Exact', "
                                  "or give the IC as a formula.")
                elif any(a not in _per_ax for a in _need):
                    errors.append("Exact initial condition from a file needs every spatial axis periodic (the file "
                                  "is turned into a Fourier series) -- add periodic BC rows, or untick 'Exact'.")
                if not (getattr(self, "forward_ic_file", "") or "").strip():
                    errors.append("Exact initial condition from a file: no IC file is given.")
            if int(getattr(self, "ic_file_fourier_modes", 0) or 0) < 0:
                errors.append("Exact initial condition from a file: the number of Fourier modes must be 0 (all) or more.")
            for _i, _h in enumerate(_hard):
                _e = _ics[_i].strip() if _i < len(_ics) else ""
                if _i == 0 and _file0:
                    continue                       # output 1's IC comes from the file
                if _h and (not _e or "x[" in _e or "np." in _e):
                    errors.append(f"Exact initial condition (output {_i + 1}): write the initial condition as a "
                                  f"formula in x, y, z (e.g. sin(pi*x)), not {_e or 'empty'!r}.")
            if self.output_transform_enabled and self.output_transform_mode == "formula" \
                    and (self.output_transform_formula or "").strip("| "):
                errors.append("Exact initial condition can't be combined with your own output transform formula -- "
                              "write the condition into the formula yourself (IC + t*u), or turn the formula off.")
        if self.periodic_inputs:
            if self.problem_dim == "ODE":
                errors.append("Exact periodicity: needs a spatial axis with a periodic boundary condition.")
            elif not _periodic_axes(self):
                errors.append("Exact periodicity: no boundary condition is periodic -- add a periodic BC row "
                              "(or untick 'Exact periodicity' on the Boundary Conditions page).")
            else:
                # The periodic input features make every output periodic in that
                # axis; an output with no periodic condition there would be too.
                _not_per = _outputs_not_periodic(self)
                if _not_per:
                    _nm = [n.strip() for n in (self.output_names or "u").split(",")]
                    errors.append("Exact periodicity makes every output periodic, but "
                                  + ", ".join(f"{_nm[o] if o < len(_nm) else o} has no periodic boundary condition in {a}"
                                              for o, a in _not_per)
                                  + " -- add a periodic BC row for it, or untick 'Exact periodicity'.")
            if self.input_transform_enabled:
                errors.append("Exact periodicity can't be combined with the Network page's input transform -- "
                              "turn the input transform off, or write the cos/sin features into its formula yourself.")
        _hk_text = (getattr(self, "periodic_input_harmonics", "") or "").strip()
        if _hk_text:
            _hk, _hk_err = parse_periodic_harmonics(_hk_text)
            if _hk_err:
                errors.append(f"Exact periodicity harmonics: {_hk_err}")
            elif not self.periodic_inputs:
                errors.append("Exact periodicity harmonics need 'Exact periodicity' on (Boundary Conditions page) -- "
                              "tick it, or clear the harmonics.")
        if self.point_weights not in ("None", "RBA", "SA-PINN"):
            errors.append(f"Per-point weights: unknown method {self.point_weights!r} (None, RBA or SA-PINN).")
        elif self.point_weights == "RBA":
            if not (0.0 < float(self.rba_gamma) < 1.0):
                errors.append("Per-point weights (RBA): the decay gamma must be between 0 and 1.")
            if float(self.rba_eta) <= 0:
                errors.append("Per-point weights (RBA): the step eta must be positive.")
        if self.point_weights in ("RBA", "SA-PINN") and self.point_weights_lbfgs not in ("plain", "keep"):
            errors.append("Per-point weights: during L-BFGS must be 'plain' or 'keep'.")
        if self.point_weights == "SA-PINN" and float(self.sa_lr) <= 0:
            errors.append("Per-point weights (SA-PINN): the learning rate must be positive.")

        if self.problem_dim == "ODE":
            _bad = [n.strip() for n in (self.output_names or "").split(",") if n.strip() in ("x", "t")]
            if _bad:
                errors.append(f"ODE problems use t as the variable (and x internally), so an output can't be "
                              f"named {', '.join(repr(b) for b in _bad)} -- rename it (e.g. y1, y2).")
            if self.network_type == "STMsFFN":
                errors.append("STMsFFN needs space and time; an ODE has only t -- use MsFFN.")

        # Output names go into both scripts' equations as Python names, next
        # to the coordinates, the network's own output array (y), the modules
        # (np, dde, torch) and the math functions: a clash crashed the script
        # (np, lambda, "my u") or, with y, silently trained a different
        # problem in Solve (y = y[:, 0:1] replaced the network output).
        import keyword as _kw_out
        import re as _re_out
        from pinnstudio.core.constants import RESERVED as _RES_OUT
        _onames = [n.strip() for n in (self.output_names or "").split(",")][:int(self.num_outputs or 1)]
        _seen_out = set()
        for _on in _onames:
            if not _on:
                continue
            if not _on.isidentifier() or _kw_out.iskeyword(_on):
                errors.append(f"Output name '{_on}' can't be used in the equations: use letters, digits and _ "
                              f"(not starting with a digit), and not a Python word such as lambda.")
            elif (_on in _RES_OUT and _on != "u" and not (self.problem_dim == "ODE" and _on in ("x", "t"))) \
                    or _re_out.match(r"^d[A-Za-z]\w*_[xyzt]+$", _on):
                errors.append(f"Output name '{_on}' is already used for something else (a coordinate, the "
                              f"array y the outputs are read from, a module, a math function or a side name) -- pick another "
                              f"name (e.g. u1, u2).")
            if _on in _seen_out:
                errors.append(f"Output name '{_on}' is used for two outputs -- give each output its own name.")
            _seen_out.add(_on)

        # Derivative names in the equations: both generators build a fixed set (first
        # and second derivatives, the third x-derivative in 1D, and fourth-order
        # ones of the forms xxxx/xxyy/xxtt/...). A name outside it passed here and
        # stopped both scripts with NameError at the first training step.
        _bad_d = _unsupported_derivatives(self)
        if _bad_d:
            errors.append("Equations: " + ", ".join(_bad_d) + (" is" if len(_bad_d) == 1 else " are")
                          + " not available (see Derivative syntax on the Equations page) -- write the equation with "
                          "the derivatives PINNStudio provides, e.g. a third derivative as a new output.")
        if "integral(" in (self.pde_expressions or ""):
            if not (self.problem_dim == "ODE" or (self.problem_dim == "1D" and self.steady_state)):
                errors.append("integral(...) terms are available for ODE problems (and steady 1D problems): "
                              "the integral runs over the one variable, from its start to the current point.")
            if not isinstance(self.integral_points, int) or not 2 <= self.integral_points <= 200:
                errors.append(f"Integral quadrature points must be between 2 and 200; got {self.integral_points!r}.")
            if "s" in [n.strip() for n in (self.output_names or "").split(",")]:
                errors.append("An output can't be named 's' in a problem with integral(...) terms: s is the integration variable.")
        import re as _re_frv
        if _re_frv.search(r"(?<![\w.])frac\(", self.pde_expressions or ""):
            _sd = {"1D": 1, "2D": 2, "3D": 3}.get(self.problem_dim)
            try:
                _res = [int(float(v)) for v in str(self.fractional_resolution).replace(";", ",").split(",") if v.strip()]
            except ValueError:
                _res = None
            if _sd is None:
                errors.append("frac(...) (fractional operator) needs a 1D, 2D or 3D problem.")
            elif not _res or len(_res) != _sd or min(_res) < 2:
                errors.append(f"Fractional resolution needs {_sd} whole number(s) of at least 2 for a {self.problem_dim} problem "
                              f"(directions..., then Grunwald-Letnikov points); got {self.fractional_resolution!r}.")
            if self.fractional_meshtype not in ("static", "dynamic"):
                errors.append(f"Fractional mesh must be 'static' or 'dynamic'; got {self.fractional_meshtype!r}.")
            elif self.fractional_meshtype == "static" and (self.problem_dim != "1D" or self.geometry_type != "Interval"):
                errors.append("A static fractional mesh works only on a 1D Interval -- use dynamic.")
            _a = str(self.fractional_alpha or "").strip()
            try:
                _af = float(_a)
                if not 0 < _af < 2:
                    errors.append(f"Fractional order alpha must be between 0 and 2; got {_af}.")
            except ValueError:
                _inv_names = []
                if self.problem_type == "Inverse":
                    try:
                        import json as _jfr
                        _inv_names = [v.get("name") for v in _jfr.loads(self.inverse_variables_json or "[]")]
                    except (ValueError, TypeError, AttributeError):
                        _inv_names = []
                try:
                    from pinnstudio.core import constants as _cfr
                    _const_names = [n for n, _v in _cfr.parse(self.constants or "")]
                except Exception:
                    _const_names = []
                if _a not in _inv_names and _a not in _const_names:
                    errors.append(f"Fractional order alpha must be a number, a constant or an inverse variable's name; got {_a!r}.")
            if self.adapt_method == "RAR" or self.time_adaptive or self.ic_pretrain:
                errors.append("frac(...) problems can't use RAR, Time-Adaptive training or IC pre-training "
                              "(DeepXDE's fractional data keeps its own collocation points).")
        if (self.loss_weights_from_initial or 0) < 0:
            errors.append("'Scale by initial losses' needs c > 0.")
        elif self.loss_weights_from_initial and self.time_adaptive and not self.steady_state:
            errors.append("'Scale by initial losses' isn't available with Time-Adaptive training -- "
                          "turn one of them off.")

        if self.network_type in ("MsFFN", "STMsFFN"):
            from pinnstudio.core.codegen import _parse_sigmas
            for _lbl, _txt in (("Fourier scales", self.msffn_sigmas),) + (
                    (("Time scales", self.msffn_sigmas_t),) if self.network_type == "STMsFFN" else ()):
                try:
                    _sg = _parse_sigmas(_txt)
                    if not _sg or any(v <= 0 for v in _sg):
                        raise ValueError
                except ValueError:
                    errors.append(f"{self.network_type}: {_lbl} must be positive numbers separated by commas "
                                  f"(e.g. 1, 10); got {_txt!r}.")
            if self.network_type == "STMsFFN" and self.steady_state:
                errors.append("STMsFFN separates space and time, so it needs a time-dependent problem; "
                              "use MsFFN for a steady one.")
            if (self.network_type == "STMsFFN" and self.input_transform_enabled
                    and (self.input_transform_mode or "scale") == "formula"):
                _feats = [f.strip() for f in (self.input_feature_formula or "").split(";") if f.strip()]
                import re as _re_st
                _last = _feats[-1] if _feats else ""
                # the last feature must be a function of t alone (t itself, or e.g. DeepXDE's scaled (t - 0.5)*2*sqrt(3))
                if _feats and (not _re_st.search(r"\bt\b", _last) or _re_st.search(r"\b[xyz]\b", _last)):
                    errors.append("STMsFFN takes the network's last input as time: with an input-feature formula, "
                                  "end it with a feature of t alone (e.g. 'cos(x); sin(x); t') or use MsFFN.")
            if isinstance(self.layers, (list, tuple)) and len(self.layers) >= 3 and self.layers[1] < 2:
                errors.append(f"{self.network_type}: the first hidden layer needs at least 2 neurons "
                              "(half of them are cosine and half sine Fourier features).")
            elif isinstance(self.layers, (list, tuple)) and len(self.layers) >= 3 and self.layers[1] % 2:
                errors.append(f"{self.network_type}: the first hidden layer needs an even number of neurons "
                              f"(half cosine, half sine Fourier features); got {self.layers[1]}.")
            if isinstance(self.layers, (list, tuple)) and len(self.layers) < 3:
                errors.append(f"{self.network_type} needs at least one hidden layer.")

        if (self.constants or "").strip() not in ("", "[]"):
            try:
                from pinnstudio.core.codegen import _constant_values
                _constant_values(self)
            except ValueError as _ce:
                errors.append(str(_ce))

        if not isinstance(self.layers, (list, tuple)) or len(self.layers) < 2:
            errors.append(
                "Network layers must be a list of at least 2 sizes (input and "
                f"output); got {self.layers!r}."
            )
        else:
            for _n in self.layers:
                if not isinstance(_n, int) or _n < 1:
                    errors.append(
                        f"Every network layer size must be a positive integer; "
                        f"found {_n!r} in layers={self.layers!r}."
                    )
                    break

        if self.num_domain <= 0:
            errors.append(f"Domain points (num_domain) must be positive; got {self.num_domain}.")
        if self.num_boundary < 0:
            errors.append(f"Boundary points (num_boundary) cannot be negative; got {self.num_boundary}.")
        if self.num_initial < 0:
            errors.append(f"Initial points (num_initial) cannot be negative; got {self.num_initial}.")
        if self.num_test < 0:
            errors.append(f"Test points (num_test) cannot be negative; got {self.num_test}.")

        # self.iterations / self.iterations2 ("Phase 1"/"Phase 2 iterations")
        # are only actually read at training time when the Optimizer
        # Scheduler is off -- this mirrors codegen.py's own gate for which
        # iteration source is used (config.optimizer_scheduler and
        # len(config.scheduler_phases) > 0, see _sched_active throughout
        # codegen.py). When the scheduler *is* active, those two legacy
        # fields are never read at all, so unconditionally requiring
        # self.iterations > 0 here rejected otherwise-valid configs: the
        # scheduler is ON by default in the GUI (with its own default Adam
        # + L-BFGS phases, both with a real iteration count), while the
        # legacy "Phase 1 iterations" spinbox is hidden and defaults to 0
        # of its own accord. Loading a built-in template happens to also
        # set that hidden spinbox to a real value as a side effect, so this
        # only ever surfaced when building a config from scratch without
        # loading a template first -- PDE/IC/BC filled in, default
        # scheduler phases showing, yet validate() still failed on a field
        # that was never going to be used for that run.
        _sched_active = bool(self.optimizer_scheduler) and bool((self.scheduler_phases or "").strip())
        if not _sched_active:
            if self.iterations <= 0:
                errors.append(f"Phase 1 iterations must be positive; got {self.iterations}.")
            if self.iterations2 < 0:
                errors.append(f"Phase 2 iterations cannot be negative; got {self.iterations2}.")
        if self.learning_rate <= 0:
            errors.append(f"Learning rate must be positive; got {self.learning_rate}.")
        if self.weight_decay < 0:
            errors.append(f"Weight decay cannot be negative; got {self.weight_decay}.")
        elif self.weight_decay > 0 and self.network_type in ("PFNN", "MsFFN", "STMsFFN"):
            errors.append(f"Weight decay can't be used with a {self.network_type} network (DeepXDE's {self.network_type} "
                          "has no regularization): set it to 0, or use an FNN.")

        if self.problem_dim not in ("1D", "2D", "3D", "ODE"):
            errors.append(f"problem_dim must be '1D', '2D', '3D' or 'ODE'; got {self.problem_dim!r}.")
        if self.problem_type not in ("Forward", "Inverse"):
            errors.append(f"problem_type must be 'Forward' or 'Inverse'; got {self.problem_type!r}.")

        if self.x_min >= self.x_max:
            errors.append(f"x_min ({self.x_min}) must be less than x_max ({self.x_max}).")
        if self.problem_dim in ("2D", "3D") and self.y_min >= self.y_max:
            errors.append(f"y_min ({self.y_min}) must be less than y_max ({self.y_max}).")
        if self.problem_dim == "3D" and self.z_min >= self.z_max:
            errors.append(f"z_min ({self.z_min}) must be less than z_max ({self.z_max}).")
        if not self.steady_state and self.t_min >= self.t_max:
            errors.append(f"t_min ({self.t_min}) must be less than t_max ({self.t_max}).")

        if self.num_outputs < 1:
            errors.append(f"num_outputs must be at least 1; got {self.num_outputs}.")
        else:
            _names = [n for n in (self.output_names or "").split(",") if n.strip()]
            if len(_names) < self.num_outputs:
                errors.append(
                    f"output_names ({self.output_names!r}) has fewer entries than "
                    f"num_outputs ({self.num_outputs})."
                )

        # JSON-encoded fields: a hand-edited file can put invalid JSON in
        # any of these, which would otherwise only surface as a confusing
        # crash the moment codegen tries to json.loads() it.
        import json as _json_cfg
        for _field in (
            "scheduler_phases", "custom_bc_json", "bc_boundary_json",
            "bc_edge_json", "inverse_variables_json", "inverse_obs_files_json",
            "geom_custom_shapes_json", "training_monitors",
        ):
            _raw = getattr(self, _field, "") or ""
            if _raw.strip():
                try:
                    _json_cfg.loads(_raw)
                except (ValueError, TypeError) as _e:
                    errors.append(f"{_field} is not valid JSON: {_e}")

        # Custom geometry: geom_custom_shapes_json must actually describe at
        # least one recognized shape, or there's nothing to build a geometry
        # from (the GUI should never let this happen via normal use, but a
        # hand-edited or old config file could leave it empty). This mirrors
        # the light-touch validation style used elsewhere in this method --
        # it catches the crash-causing case (nothing to build) without
        # trying to deeply validate every shape's numeric parameters, the
        # same way geom_radius/geom_triangle_vertices etc. aren't validated
        # for the other geometry types today.
        if self.geometry_type == "Custom":
            _raw_shapes = getattr(self, "geom_custom_shapes_json", "") or ""
            _KNOWN_SHAPE_TYPES = ("Rectangle", "Disk", "Ellipse", "Triangle", "Polygon", "Cuboid", "Sphere")
            try:
                _shapes_cfg = _json_cfg.loads(_raw_shapes) if _raw_shapes.strip() else []
            except (ValueError, TypeError):
                _shapes_cfg = None  # already reported as invalid JSON above
            if _shapes_cfg is not None:
                if not isinstance(_shapes_cfg, list) or len(_shapes_cfg) == 0:
                    errors.append(
                        "Geometry Type is 'Custom' but no shapes have been "
                        "added; add at least one shape in the Custom "
                        "geometry builder."
                    )
                elif not all(
                    isinstance(_s, dict) and _s.get("type") in _KNOWN_SHAPE_TYPES
                    for _s in _shapes_cfg
                ):
                    errors.append(
                        "geom_custom_shapes_json contains a shape with an "
                        "unrecognized or missing 'type' (expected one of "
                        f"{', '.join(_KNOWN_SHAPE_TYPES)})."
                    )

        # When the scheduler path is what's actually going to train (see
        # _sched_active above), it needs the same "something will actually
        # run" guarantee that self.iterations > 0 gave the legacy path --
        # an empty phase list (every phase removed in the GUI, still
        # possible with the scheduler left on) or every phase sitting at 0
        # iterations would otherwise train for 0 steps with no error at all.
        if _sched_active:
            try:
                _phases_cfg = _json_cfg.loads(self.scheduler_phases)
            except (ValueError, TypeError):
                _phases_cfg = None  # already reported as invalid JSON above
            if _phases_cfg is not None:
                if not isinstance(_phases_cfg, list) or len(_phases_cfg) == 0:
                    errors.append(
                        "Optimizer Scheduler is enabled but has no phases "
                        "configured; add at least one phase, or turn the "
                        "scheduler off and set Phase 1/Phase 2 iterations "
                        "instead."
                    )
                elif not any(
                    isinstance(_p, dict) and isinstance(_p.get("iterations"), (int, float))
                    and _p.get("iterations", 0) > 0
                    for _p in _phases_cfg
                ):
                    errors.append(
                        "Every configured Optimizer Scheduler phase has 0 "
                        "iterations; at least one phase needs a positive "
                        "iteration count for training to do anything."
                    )

        # ea_files is the one exception: it's encoded with repr()/parsed
        # with ast.literal_eval (a list of (time, path[, output_selector])
        # tuples) elsewhere in this codebase, not json.dumps/json.loads --
        # so it must be checked the same way, not lumped in with the
        # JSON-encoded fields above (which would reject every legitimate
        # value, since a Python tuple/None literal isn't valid JSON).
        _raw_ea = getattr(self, "ea_files", "") or ""
        if _raw_ea.strip():
            import ast as _ast_cfg
            try:
                _ast_cfg.literal_eval(_raw_ea)
            except (ValueError, TypeError, SyntaxError) as _e:
                errors.append(f"ea_files is not valid: {_e}")

        # Inverse mode needs at least one real observed-data file path to
        # fit against. Without one, codegen.py's _parse_inverse_obs_files()
        # falls all the way through to an empty inverse_data_file, and the
        # generated script doesn't fail until deep inside its data loader
        # tries to read from "" -- an uncaught FileNotFoundError with no
        # hint the actual problem is an unset observed-data path. This is
        # reachable from the live GUI today: several built-in templates
        # substitute a PDE constant for a trainable variable in Inverse
        # mode (INVERSE_AUTO_CONST) without also auto-seeding a matching
        # observed-data file (INVERSE_AUTO_VARS/OBS) -- e.g. "1D Heat" --
        # since Inverse mode isn't gated per-template and no ground-truth
        # data is bundled for every template. This check mirrors codegen's
        # own fallback order exactly: prefer inverse_obs_files_json's own
        # per-row paths, falling back to the legacy single-file
        # inverse_data_file field only when none of that JSON's rows have
        # a path set -- so it flags exactly the configs that would
        # otherwise crash, not ones that legitimately rely on the legacy
        # field.
        if self.problem_type == "Inverse":
            # Trainable variable names go into the equations as written, so
            # they must be Python names: "my var" or "lambda" would make
            # both scripts fail (the variable itself is defined as my_var).
            import keyword as _kw
            try:
                _vars = _json_cfg.loads(self.inverse_variables_json or "[]") or []
            except (ValueError, TypeError):
                _vars = []
            for _v in _vars if isinstance(_vars, list) else []:
                _nm = str((_v or {}).get("name", "") if isinstance(_v, dict) else "").strip()
                if _nm and (not _nm.isidentifier() or _kw.iskeyword(_nm)):
                    errors.append(f'Trainable variable "{_nm}" can\'t be used as a name in the equations: use '
                                  f'letters, digits and _ (not starting with a digit), and not a Python word '
                                  f'such as lambda.')
        if self.problem_type == "Inverse":
            _has_obs_path = False
            _raw_obs = getattr(self, "inverse_obs_files_json", "") or ""
            if _raw_obs.strip():
                try:
                    _parsed_obs = _json_cfg.loads(_raw_obs)
                except (ValueError, TypeError):
                    _parsed_obs = []
                for _of in (_parsed_obs or []):
                    if str((_of or {}).get("path") or "").strip():
                        _has_obs_path = True
                        break
            if not _has_obs_path and str(self.inverse_data_file or "").strip():
                _has_obs_path = True
            if not _has_obs_path:
                errors.append(
                    "Inverse mode needs at least one observed-data file to fit "
                    "against, but no observation row has a file selected."
                )

        if int(self.cpu_threads or 0) < 0:
            errors.append(f"CPU threads must be 0 (Automatic) or more; got {self.cpu_threads}.")
        if self.train_device not in ("auto", "cpu"):
            errors.append(f'Train on must be "auto" or "cpu"; got {self.train_device!r}.')
        if self.gpu_device_index < 0:
            errors.append(f"GPU device index cannot be negative; got {self.gpu_device_index}.")
        if not (0.0 < self.gpu_memory_fraction <= 1.0):
            errors.append(
                f"GPU memory fraction must be greater than 0 and at most 1; "
                f"got {self.gpu_memory_fraction}."
            )

        if self.use_random_seed and not isinstance(self.random_seed, int):
            errors.append(f"Random seed must be an integer; got {self.random_seed!r}.")

        if self.sweep_enabled:
            if self.sweep_mode not in ("oat", "grid", "zip", "bayes"):
                errors.append(
                    f"Parameter Sweep mode must be 'oat', 'grid', 'zip' or 'bayes'; got {self.sweep_mode!r}."
                )
            if str(self.sweep_include_baseline) not in ("auto", "on", "off", "True", "False"):
                errors.append(f"Parameter Sweep baseline must be 'auto', 'on' or 'off'; got {self.sweep_include_baseline!r}.")
            if self.sweep_mode == "bayes":
                if not isinstance(self.sweep_bayes_calls, int) or self.sweep_bayes_calls < 2:
                    errors.append("Bayesian search needs at least 2 runs (the baseline and one more).")
                if not isinstance(self.sweep_bayes_initial, int) or self.sweep_bayes_initial < 1:
                    errors.append("Bayesian search needs at least 1 random starting run.")
                if self.sweep_bayes_objective not in ("loss", "loss_unweighted", "l2"):
                    errors.append(f"Bayesian search objective must be 'loss', 'loss_unweighted' or 'l2'; "
                                  f"got {self.sweep_bayes_objective!r}.")
                elif self.sweep_bayes_objective == "l2" and not (
                        (self.ea_files and self.ea_files != "[]") or self.ea_ref_mode == "formula"):
                    errors.append("Bayesian search on the L2 error needs Error Analysis reference data "
                                  "(files or an exact-solution formula) -- or minimize the final loss instead.")
            try:
                _sweep_params = _json_cfg.loads(self.sweep_parameters or "[]")
            except (ValueError, TypeError):
                _sweep_params = None
            if not isinstance(_sweep_params, list):
                errors.append(
                    "Parameter Sweep's configured parameters are not valid JSON; "
                    "this usually means a hand-edited save file -- re-add the "
                    "swept parameters from the Parameter Sweep tab."
                )
            elif not _sweep_params:
                errors.append(
                    "Parameter Sweep is enabled but no parameters have been "
                    "added -- add at least one from the Parameter Sweep tab, "
                    "or turn Parameter Sweep off to run a normal single Solve."
                )
            else:
                # Importing here (not at module level) avoids any import-
                # order coupling between config.py and sweep_registry.py --
                # same lazy-import style this method already uses for json.
                from pinnstudio.core import sweep_registry as _sweep_reg
                _available_ids = {p.id for p in _sweep_reg.available_params(self)}
                _swept_ids = [_sp.get("id") for _sp in _sweep_params if isinstance(_sp, dict)]
                if "inv_obs_grid_n" in _swept_ids and "inv_obs_random_n" in _swept_ids:
                    errors.append("Parameter Sweep: 'Measured data: grid points per axis' and 'Measured data: "
                                  "random points' each set how the measured data are reduced, so they can't be "
                                  "swept together -- sweep one of them.")
                # Collected alongside the per-entry checks below so the
                # "zip" mode length check after this loop only compares
                # entries that are themselves well-formed -- an entry
                # that already has its own error gets None here and is
                # skipped, rather than piling on a second, confusing
                # error about its (meaningless) length too.
                _entry_lengths = []
                for _si, _sp in enumerate(_sweep_params):
                    if not isinstance(_sp, dict) or "id" not in _sp or "mode" not in _sp:
                        errors.append(
                            f"Parameter Sweep entry #{_si + 1} is missing its "
                            f"'id' or 'mode'; got {_sp!r}."
                        )
                        _entry_lengths.append(None)
                        continue
                    _pid, _pmode = _sp.get("id"), _sp.get("mode")
                    if _pid not in _available_ids:
                        errors.append(
                            f"Parameter Sweep entry #{_si + 1} ('{_pid}') is not "
                            "a sweepable parameter for this problem's current "
                            "setup (e.g. a scheduler-phase parameter when the "
                            "Optimizer Scheduler is off, or that phase no "
                            "longer exists) -- remove and re-add it."
                        )
                        _entry_lengths.append(None)
                        continue
                    if _pmode == "list":
                        _vals = _sp.get("values")
                        if not isinstance(_vals, list) or len(_vals) == 0:
                            errors.append(
                                f"Parameter Sweep entry #{_si + 1} ('{_pid}') "
                                "needs at least one value."
                            )
                            _entry_lengths.append(None)
                        else:
                            _entry_lengths.append(len(_vals))
                    elif _pmode in ("linear", "log"):
                        _pmin, _pmax, _pn = _sp.get("min"), _sp.get("max"), _sp.get("n")
                        _entry_ok = True
                        if not isinstance(_pn, int) or _pn < 2:
                            errors.append(
                                f"Parameter Sweep entry #{_si + 1} ('{_pid}') "
                                f"needs at least 2 steps; got {_pn!r}."
                            )
                            _entry_ok = False
                        if not isinstance(_pmin, (int, float)) or not isinstance(_pmax, (int, float)):
                            errors.append(
                                f"Parameter Sweep entry #{_si + 1} ('{_pid}') "
                                "needs numeric min/max values."
                            )
                            _entry_ok = False
                        elif _pmin >= _pmax:
                            errors.append(
                                f"Parameter Sweep entry #{_si + 1} ('{_pid}') "
                                f"needs min < max; got min={_pmin}, max={_pmax}."
                            )
                            _entry_ok = False
                        elif _pmode == "log" and (_pmin <= 0 or _pmax <= 0):
                            errors.append(
                                f"Parameter Sweep entry #{_si + 1} ('{_pid}') "
                                "uses log spacing, which needs both min and max "
                                f"to be positive; got min={_pmin}, max={_pmax}."
                            )
                            _entry_ok = False
                        _entry_lengths.append(_pn if _entry_ok and isinstance(_pn, int) else None)
                    else:
                        errors.append(
                            f"Parameter Sweep entry #{_si + 1} ('{_pid}') has "
                            f"an unrecognized mode {_pmode!r} -- expected "
                            "'list', 'linear', or 'log'."
                        )
                        _entry_lengths.append(None)

                # "zip" ("Specified combinations", COMSOL's term) runs
                # each parameter's Nth value together as one combination
                # -- e.g. P1=[1,2,3] and P2=[10,20,30] gives exactly 3
                # runs, (1,10)/(2,20)/(3,30), never the 9-run Cartesian
                # product "grid" mode would give. That only makes sense
                # when every parameter has the same number of values.
                if self.sweep_mode == "zip":
                    _valid_lengths = [_l for _l in _entry_lengths if _l is not None]
                    if len(_valid_lengths) > 1 and len(set(_valid_lengths)) > 1:
                        errors.append(
                            "Specified Combinations mode needs every swept parameter to "
                            f"have the same number of values; got {_valid_lengths} -- "
                            "adjust the value lists/ranges so they match."
                        )

        if self.training_monitors_enabled:
            _raw_tm = (self.training_monitors or "[]").strip()
            try:
                _monitors_cfg = _json_cfg.loads(_raw_tm) if _raw_tm else []
            except (ValueError, TypeError):
                _monitors_cfg = None  # already reported as invalid JSON above
            if _monitors_cfg is not None:
                if not isinstance(_monitors_cfg, list) or len(_monitors_cfg) == 0:
                    errors.append(
                        "Training Monitors is enabled but no monitors have "
                        "been added -- add at least one row in the Training "
                        "Monitors panel, or turn it off."
                    )
                else:
                    _dim_map = {"1D": 1, "2D": 2, "3D": 3}
                    _expected_dim = _dim_map.get(self.problem_dim, 1) + (0 if self.steady_state else 1)
                    for _mi, _mon in enumerate(_monitors_cfg):
                        if not isinstance(_mon, dict):
                            errors.append(f"Training Monitor #{_mi + 1} is not a valid entry; got {_mon!r}.")
                            continue
                        _mname = (_mon.get("name") or "").strip()
                        _mexpr = (_mon.get("expr") or "").strip()
                        _mperiod = _mon.get("period")
                        _mpoints = _mon.get("points")
                        if not _mname:
                            errors.append(f"Training Monitor #{_mi + 1} needs a name.")
                        if not _mexpr:
                            errors.append(f"Training Monitor #{_mi + 1} ('{_mname or '?'}') needs at least one expression.")
                        if not isinstance(_mperiod, int) or _mperiod <= 0:
                            errors.append(
                                f"Training Monitor #{_mi + 1} ('{_mname or '?'}') needs a "
                                f"positive integer period; got {_mperiod!r}."
                            )
                        if not isinstance(_mpoints, list) or len(_mpoints) == 0:
                            errors.append(
                                f"Training Monitor #{_mi + 1} ('{_mname or '?'}') needs at "
                                "least one point to watch."
                            )
                        else:
                            for _pi, _pt in enumerate(_mpoints):
                                if not isinstance(_pt, list) or len(_pt) != _expected_dim:
                                    errors.append(
                                        f"Training Monitor #{_mi + 1} ('{_mname or '?'}') point "
                                        f"#{_pi + 1} ({_pt!r}) must have exactly {_expected_dim} "
                                        f"coordinate(s) for this {self.problem_dim}"
                                        f"{'' if self.steady_state else '+time'} problem."
                                    )

        return errors



def phases_from_legacy(config):
    """Training Phases equivalent to the older single-optimizer fields
    (optimizer / iterations / learning_rate, then optimizer2 / iterations2)
    -- the same phases the exported script already synthesizes from them.
    Used so a configuration that still sets those fields (a DeepXDE
    example, an older save) shows -- and trains with -- what the Training
    Phases panel says: before this, such a config trained from the hidden
    fields while the panel showed unrelated phases that edits went into."""
    phases = []
    if int(config.iterations or 0) > 0:
        phases.append({"optimizer": config.optimizer or "adam", "iterations": int(config.iterations),
                       "lr": float(config.learning_rate), "decay_type": "none"})
    if config.optimizer2 and config.optimizer2 != "none" and int(config.iterations2 or 0) > 0:
        phases.append({"optimizer": config.optimizer2, "iterations": int(config.iterations2),
                       "lr": float(config.learning_rate), "decay_type": "none"})
    return phases


def use_training_phases(config):
    """In place: a config with the scheduler off gets the equivalent
    Training Phases and the scheduler on (see phases_from_legacy).
    Returns the config."""
    import json as _json_ph
    if not config.optimizer_scheduler:
        phases = phases_from_legacy(config)
        if phases:
            config.scheduler_phases = _json_ph.dumps(phases)
            config.optimizer_scheduler = True
            config.scheduler_same_weights = True
    return config


_DERIV_SUPPORTED = {
    # (dimension, steady): derivative suffixes both generators define
    ("1D", False): {"x", "t", "xx", "tt", "xt", "xxx", "xxxx", "xxtt", "tttt"},
    ("1D", True): {"x", "xx", "xxx", "xxxx"},
    ("2D", False): {"x", "y", "t", "xx", "yy", "xy", "tt", "xt", "yt", "xxxx", "yyyy", "xxyy", "xxtt", "yytt"},
    ("2D", True): {"x", "y", "xx", "yy", "xy", "xxxx", "yyyy", "xxyy"},
    ("3D", False): {"x", "y", "z", "t", "xx", "yy", "zz", "xy", "xz", "yz", "tt", "xt", "yt", "zt",
                    "xxxx", "yyyy", "zzzz", "xxyy", "xxzz", "yyzz", "xxtt", "yytt", "zztt"},
    ("3D", True): {"x", "y", "z", "xx", "yy", "zz", "xy", "xz", "yz", "xxxx", "yyyy", "zzzz", "xxyy", "xxzz", "yyzz"},
    ("ODE", False): {"t", "tt", "ttt", "tttt"},
}


def _unsupported_derivatives(config):
    """Derivative names d<output>_<axes> in the equations that the generators do not build."""
    import re as _re_d
    dim = config.problem_dim
    key = ("ODE", False) if dim == "ODE" else (dim, bool(config.steady_state))
    ok = _DERIV_SUPPORTED.get(key)
    if ok is None:
        return []
    names = [n.strip() for n in (config.output_names or "u").split(",") if n.strip()]
    text = config.pde_expressions or ""
    bad = []
    for n in names:
        for m in _re_d.finditer(r"(?<![\w.])d" + _re_d.escape(n) + r"_([xyzt]+)(?![\w])", text):
            if m.group(1) not in ok and m.group(0) not in bad:
                bad.append(m.group(0))
    return bad


def _outputs_not_periodic(config):
    """[(output, axis)]: a periodic axis on which the output has no periodic
    boundary condition (Boundary Conditions rows, or the legacy per-side types)."""
    import json as _json_np
    axes = _periodic_axes(config)
    if not axes:
        return []
    n = int(config.num_outputs or 1)
    try:
        rows = _json_np.loads(config.custom_bc_json) if (config.custom_bc_json or "").strip() else []
    except ValueError:
        rows = []
    if not rows:
        lt = [t.strip() for t in (config.bc_left_types or "").split(",")]
        bt = [t.strip() for t in (config.bc_bottom_types or "").split(",")]
        out = []
        for o in range(n):
            if "x" in axes and (o >= len(lt) or lt[o] != "Periodic"):
                out.append((o, "x"))
            if "y" in axes and (o >= len(bt) or bt[o] != "Periodic"):
                out.append((o, "y"))
        return out
    have = set()
    for r in rows:
        if isinstance(r, dict) and str(r.get("type", "")).lower() == "periodic":
            try:
                have.add((int(r.get("component", 0) or 0), str(r.get("axis", "x") or "x")))
            except (TypeError, ValueError):
                pass
    return [(o, a) for a in axes for o in range(n) if (o, a) not in have]


def parse_periodic_harmonics(text):
    """The harmonics k of 'Exact periodicity' from text such as "1,2,4,8"
    (commas or spaces) -> (list of ints, error message or ""). Empty text
    gives [1], the single cos/sin pair of 1.6."""
    text = (text or "").replace(";", ",").replace(" ", ",")
    parts = [p for p in text.split(",") if p.strip()]
    if not parts:
        return [1], ""
    ks = []
    for p in parts:
        try:
            v = float(p)
        except ValueError:
            return [], f"{p.strip()!r} is not a number -- write whole numbers such as 1,2,4,8."
        if v != int(v) or v < 1:
            return [], f"{p.strip()} is not a positive whole number -- write whole numbers such as 1,2,4,8."
        if int(v) in ks:
            return [], f"{int(v)} appears twice."
        ks.append(int(v))
    if len(ks) > 64:
        return [], "at most 64 harmonics."
    return ks, ""


def _periodic_axes(config):
    """The spatial axes ("x", "y", "z") that carry a periodic boundary
    condition -- Boundary Conditions panel rows, or the legacy per-side
    types of a template without panel rows."""
    import json as _json_pa
    axes = []
    try:
        rows = _json_pa.loads(config.custom_bc_json) if (config.custom_bc_json or "").strip() else []
    except ValueError:
        rows = []
    for r in rows:
        if isinstance(r, dict) and str(r.get("type", "")).lower() == "periodic":
            a = str(r.get("axis", "x") or "x")
            if a not in axes:
                axes.append(a)
    if not rows:
        if "Periodic" in (config.bc_left_types or "") + (config.bc_right_types or ""):
            axes.append("x")
        if config.problem_dim in ("2D", "3D") and "Periodic" in (config.bc_bottom_types or "") + (config.bc_top_types or ""):
            axes.append("y")
    return [a for a in ("x", "y", "z") if a in axes]
